"""Cloudflare inference. Credentials stay on the backend; no automatic retries."""
from __future__ import annotations

import json
import logging
import os
import re

import httpx
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

MODEL = "@cf/openai/gpt-oss-20b"


class CloudflareModel:
    def __init__(self):
        self.account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        self.gateway = os.environ.get("CLOUDFLARE_GATEWAY_ID", "").strip()
        self._token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
        self.enabled = os.environ.get("CATALOG_CHAT_ENABLED", "false").lower() == "true"
        self.limits_confirmed = os.environ.get("CATALOG_CLOUD_LIMITS_CONFIRMED", "false").lower() == "true"
        self.last_success = False
        self.last_failure = None

    @property
    def configured(self):
        return bool(re.fullmatch(r"[a-fA-F0-9]{32}", self.account)
                    and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", self.gateway) and self._token)

    @property
    def ready(self):
        return self.configured and self.enabled and self.limits_confirmed

    def status(self):
        # Health checks never generate tokens or transmit questions/documents.
        return {"provider": "cloudflare", "model": MODEL, "configured": self.configured,
                "enabled": self.ready, "reachable": self.last_success, "installed": self.configured,
                "verified": self.last_success}

    async def structured(self, system, context, schema, *, json_object=False, prompted_json=False):
        if not self.ready:
            raise ValueError("Hosted chat is not enabled")
        # The model-in-path API is required for Workers AI prepaid Gateway billing.
        url = f"https://api.cloudflare.com/client/v4/accounts/{self.account}/ai/run/{MODEL}"
        body = {"stream": False, "max_tokens": 896 if json_object else 2048, "temperature": 0,
                "messages": [{"role": "system", "content": "Reasoning: low\n" + system},
                             {"role": "user", "content": json.dumps(context, ensure_ascii=False)}]}
        if not prompted_json:
            # Schema-constrained decoding ran about 10x slower on Workers AI (12 vs 120 tokens/s on Nov 30, 2026),
            # so long answers ask for JSON in the prompt instead; the result is validated against the schema below.
            body["response_format"] = ({"type": "json_object"} if json_object else
                                       {"type": "json_schema", "json_schema": schema})
        headers = {"Authorization": "Bearer " + self._token, "cf-aig-gateway-id": self.gateway,
                   "cf-aig-collect-log": "true", "cf-aig-collect-log-payload": "false",
                   "cf-aig-max-attempts": "1"}
        stage = 'request'
        try:
            async with httpx.AsyncClient(trust_env=False, follow_redirects=False,
                                         timeout=httpx.Timeout(90, connect=5)) as client:
                response = await client.post(url, json=body, headers=headers)
                response.raise_for_status()
            stage = 'provider_response'
            payload = response.json()
            if payload.get("success") is False:
                raise ValueError("Provider rejected the request")
            result = payload.get("result", payload)
            stage = 'assistant_output'
            value = parse_result(result, allow_json_code_block=json_object or prompted_json, extract_object=prompted_json)
            stage = 'schema_validation'
            if prompted_json:
                value = coerce(value, schema)
            Draft202012Validator(schema).validate(value)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError, ValidationError) as error:
            self.last_success = False
            self.last_failure = {'stage': stage, 'error': type(error).__name__}
            known = {'Invalid provider response', 'Truncated response', 'Incomplete response',
                     'No assistant response', 'Provider rejected the request'}
            if isinstance(error, ValueError) and str(error) in known:
                self.last_failure['reason'] = str(error)
            if isinstance(error, httpx.HTTPStatusError):
                self.last_failure['http_status'] = error.response.status_code
            if isinstance(error, json.JSONDecodeError):
                self.last_failure['output_length'] = len(error.doc)
                self.last_failure['has_code_block'] = '```' in error.doc
            logging.getLogger(__name__).warning('Hosted inference failure: %s', self.last_failure)
            # Do not propagate remote bodies, headers, credentials or account details.
            raise ValueError("Hosted model unavailable or returned invalid JSON") from None
        self.last_success = True
        self.last_failure = None
        return value


def _key(text):
    return re.sub(r'[^a-z0-9]+', ' ', str(text).lower()).strip()


def coerce(value, schema):
    """Fit prompted (unconstrained) JSON to its schema: trim strings and lists to their limits, drop unknown keys,
    map near-miss enum values (e.g. "Labs > CRP" for "Labs › CRP") and drop list items that still do not match.
    Anything that still does not fit is left for schema validation to reject."""
    kind = schema.get('type')
    if kind == 'object' and isinstance(value, dict):
        props = schema.get('properties', {})
        out = {k: coerce(v, props[k]) for k, v in value.items() if k in props or schema.get('additionalProperties', True)}
        for key in schema.get('required', []):
            if key not in out and props.get(key, {}).get('type') == 'array':
                out[key] = []
        return out
    if kind == 'array' and isinstance(value, list):
        item_schema = schema.get('items', {})
        items = [coerce(v, item_schema) for v in value]
        if 'enum' in item_schema:
            items = [v for v in items if v in item_schema['enum']]
        return items[:schema['maxItems']] if 'maxItems' in schema else items
    if kind == 'string' and isinstance(value, str):
        if 'enum' in schema and value not in schema['enum']:
            # A near-miss spelling, or a full path where the enum holds the file name.
            match = ([e for e in schema['enum'] if _key(e) == _key(value)] or
                     [e for e in schema['enum'] if '.' in e and value.replace('\\', '/').endswith('/' + e)])
            value = match[0] if match else value
        return value[:schema['maxLength']] if 'maxLength' in schema else value
    return value


def parse_result(result, *, allow_json_code_block=False, extract_object=False):
    """Accept native response and Responses-style assistant text, never reasoning."""
    if not isinstance(result, dict):
        raise ValueError("Invalid provider response")
    if result.get("status") == "incomplete" or result.get("finish_reason") == "length":
        raise ValueError("Truncated response")
    if "response" in result:
        value = result["response"]
    elif "choices" in result:
        choice = result["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("Incomplete response")
        value = choice["message"]["content"]
    else:
        text = [c["text"] for item in result.get("output", [])
                if item.get("type") == "message" and item.get("role") == "assistant"
                for c in item.get("content", []) if c.get("type") == "output_text"]
        if not text:
            raise ValueError("No assistant response")
        value = "".join(text)
    if not isinstance(value, str):
        return value
    if allow_json_code_block:
        blocks = re.findall(r'```(?:json)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```', value, re.IGNORECASE | re.DOTALL)
        if len(blocks) == 1:
            value = blocks[0].strip()
    if extract_object and not value.lstrip().startswith('{') and '{' in value and '}' in value:
        # A prompted-JSON answer may start with a short lead-in ("Here is the JSON:"); take the outer object.
        value = value[value.index('{'):value.rindex('}') + 1]
    return json.loads(value)

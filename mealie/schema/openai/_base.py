from pydantic import BaseModel


class OpenAIBase(BaseModel):
    """
    Base class for OpenAI structured-output schemas. Subclasses are passed to
    `response_format` on the chat-completions call; the wrapper validates the
    JSON response against the subclass via `model_validate_json` (with a
    validate-and-retry loop, see ADR-0003 and `mealie.services.openai.openai`).
    Null-byte stripping happens in the wrapper before validation.
    """

    __doc__ = ""  # we don't want to include the docstring in the JSON schema

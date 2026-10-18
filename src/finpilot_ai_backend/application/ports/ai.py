from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AIResult:
    """Common output metadata; fields unsupported by a provider remain None."""

    text: str
    provider: str
    model: str | None
    input_tokens: int | None = None
    output_tokens: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise ValueError("AI result text must be a string.")
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("AI result provider must be a nonempty string.")
        if self.model is not None and (not isinstance(self.model, str) or not self.model.strip()):
            raise ValueError("AI result model must be a nonempty string or None.")
        for count in (self.input_tokens, self.output_tokens):
            if count is not None and (type(count) is not int or count < 0):
                raise ValueError("Token counts must be nonnegative integers or None.")

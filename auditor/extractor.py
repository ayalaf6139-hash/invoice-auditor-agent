import base64
import mimetypes
from pathlib import Path
from typing import Callable, Optional

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from .config import GEMINI_MODEL
from .prompts import prompt_for
from .schemas import schema_for

Extractor = Callable[[str, str, Optional[str]], dict]


def image_data_url(path: str) -> str:
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    data = base64.b64encode(Path(path).read_bytes()).decode()
    return f"data:{mime};base64,{data}"


def gemini_extractor(image_path: str, version: str, hint: Optional[str] = None) -> dict:
    llm = ChatGoogleGenerativeAI(model=GEMINI_MODEL, temperature=0, max_retries=4)
    structured = llm.with_structured_output(schema_for(version))
    text = prompt_for(version)
    if hint:
        text = text + "\n\n" + hint
    message = HumanMessage(
        content=[
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": image_data_url(image_path)}},
        ]
    )
    result = structured.invoke([message], config={"run_name": f"gemini_read_invoice_{version}"})
    return result.model_dump()

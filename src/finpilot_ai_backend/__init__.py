def main() -> None:
    import uvicorn

    uvicorn.run("finpilot_ai_backend.main:create_app", factory=True, host="0.0.0.0", port=8000)

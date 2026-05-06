from openai import OpenAI

def get_llm_client():
    pass

def get_gpt_client():
    client = OpenAI(
        # api_key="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"
        api_key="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"
    )
    return client

def get_gemini_client():
    pass

def get_claude_client():
    pass
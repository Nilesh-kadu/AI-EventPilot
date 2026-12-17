from agents.supervisor_llm import get_groq_llm

llm = get_groq_llm()

response = llm.invoke(
    "Reply exactly: AI EventPilot Groq connected successfully"
)

print(response.content)

from deepeval.models import DeepEvalBaseLLM
from agents.supervisor_llm import get_groq_llm


class GroqJudge(DeepEvalBaseLLM):

    def __init__(self):
        self.model = get_groq_llm()

    def load_model(self):
        return self.model

    def get_model_name(self):
        return "Groq GPT-OSS-20B"

    def generate(self, prompt: str, schema=None):

        model = self.load_model()

        if schema is not None:
            structured_model = model.with_structured_output(
                schema,
                method="json_schema",
                strict=True
            )
            return structured_model.invoke(prompt)

        return model.invoke(prompt).content

    async def a_generate(self, prompt: str, schema=None):

        model = self.load_model()

        if schema is not None:
            structured_model = model.with_structured_output(
                schema,
                method="json_schema",
                strict=True
            )
            return await structured_model.ainvoke(prompt)

        response = await model.ainvoke(prompt)
        return response.content

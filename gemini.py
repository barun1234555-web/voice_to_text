
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"]
)

transcript = """
An operating system is system software that acts
as an interface between the user and computer
hardware. It manages processes, memory, files
and input/output devices.
"""

prompt = f"""
You are an educational assistant.

Convert the following lecture transcript into
structured study notes.

Requirements:

1. Extract all important concepts.
2. Explain each concept clearly.
3. Do not invent information.
4. Preserve technical terminology in English.
5. Generate the notes in English.

Lecture transcript:
{transcript}
"""

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)

print(response.text)

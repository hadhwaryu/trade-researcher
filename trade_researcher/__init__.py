"""Trade Researcher: social chatter, hard events and market reaction, synthesized into a forward call."""

__version__ = "0.1.0"

from dotenv import find_dotenv, load_dotenv

# Load .env at import so the config and every LLM client see the keys whichever
# entry point started the process. usecwd=True walks up from the working
# directory. Values already exported are never overridden.
load_dotenv(find_dotenv(usecwd=True))

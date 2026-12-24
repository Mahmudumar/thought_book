"""Desktop entry point for Thought Book."""

import os

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

from note_app import main


if __name__ == "__main__":
    if load_dotenv is not None:
        load_dotenv()

    env = os.getenv("ENV", "prod")
    print(f"ENV = {env}")
    if env == "prod":
        main()
    

import os

from dotenv import load_dotenv


def main():
    load_dotenv()
    print(f"Environment: {os.getenv('APP_ENV', 'development')}")


if __name__ == "__main__":
    main()

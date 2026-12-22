from app.llm.client import LLMClient
from app.sql_generator.generator import SQLGenerator


def main():

    llm = LLMClient(
        temperature=0.0,
        max_tokens=3000,
    )

    generator = SQLGenerator(llm)

    result = generator.generate(
        """
        Find the top 10 Beijing communities
        with the highest average transaction price
        during the last 12 months.
        """
    )

    print("\nStatus:")
    print(result["status"])

    print("\nSelected Tables:")
    print(result["selected_tables"])

    print("\nGenerated SQL:")
    print(result["sql"])

    print("\nExplanation:")
    print(result["explanation"])


if __name__ == "__main__":
    main()
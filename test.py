from backend import run_travel_agent
from tools.flight_tool import search_flights
from tools.tavily_tool import tavily_search

# query = "Best hotels In India !"

# results = tavily_search(query)

# print(results)

user_input = "plan a 7 days dubai trips from india"
response = run_travel_agent(
    user_input=user_input,
    thread_id = "test_user"
)

print("\nFINAL RESPONSE:\n")
print(response["answer"])
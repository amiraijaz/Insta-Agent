import requests
import json
import os

from langchain.tools import tool
from langchain_community.document_loaders import WebBaseLoader

class SearchTools:

  @tool('search internet')
  def search_internet(query: str) -> str:
    """
    Use this tool to search the internet for information. This tools returns 5 results from Google search engine.
    """
    return SearchTools.search(query)

  @tool('search instagram')
  def search_instagram(query: str) -> str:
    """
    Use this tool to search Instagram. This tools returns 5 results from Instagram pages.
    """
    return SearchTools.search(f"site:instagram.com {query}", limit=5)

  @tool('open page')
  def open_page(url: str) -> str:
    """
    Use this tool to open a webpage and get the content.
    """
    try:
      documents = WebBaseLoader(url).load()
    except Exception as exc:
      return f"Could not open '{url}': {exc}"

    content = "\n\n".join(doc.page_content for doc in documents).strip()
    return content or f"No readable content found at '{url}'."


  def search(query, limit=5):

    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
      return "Search unavailable: SERPER_API_KEY is not set in the environment."

    url = "https://google.serper.dev/search"
    payload = json.dumps({
      "q": query,
      "num": limit,
    })
    headers = {
      'X-API-KEY': api_key,
      'Content-Type': 'application/json'
    }

    try:
      response = requests.post(url, headers=headers, data=payload, timeout=30)
      response.raise_for_status()
      results = response.json().get('organic', [])
    except requests.RequestException as exc:
      return f"Search request for '{query}' failed: {exc}"
    except ValueError:
      return f"Search for '{query}' returned an invalid (non-JSON) response."

    if not results:
      return f"No search results found for '{query}'."

    string = []
    for result in results:
      string.append(
        f"{result.get('title', 'No title')}\n"
        f"{result.get('snippet', '')}\n"
        f"{result.get('link', '')}\n\n"
      )

    return f"Search results for '{query}':\n\n" + "\n".join(string)


if __name__ == "__main__":
  print(SearchTools.open_page("https://www.python.org/"))

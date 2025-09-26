import os
import json
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
import requests
from bs4 import BeautifulSoup
from supabase import create_client, Client

load_dotenv()

# --- 1. LLM Client Setup ---
client = OpenAI(
    base_url=os.environ.get("ENDPOINT"),
    api_key=os.environ.get("API_KEY"),
)
DEPLOYMENT_NAME = os.environ.get("DEPLOYMENT_NAME")

# --- 2. Collector ---
def get_hacker_news_top_stories(limit=5):
    """Gets top story URLs from Hacker News."""
    url = "https://news.ycombinator.com/"
    try:
        response = requests.get(url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        links = soup.select('span.titleline > a')
        story_links = [link['href'] for link in links if 'http' in link['href']]
        return story_links[:limit]
    except requests.RequestException as e:
        print(f"Error fetching Hacker News: {e}")
        return []

def extract_text_from_url(url):
    """Extracts main text content from a URL."""
    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        paragraphs = soup.find_all('p')
        # Combine paragraphs into a single text blob
        blob = "\n".join([p.get_text() for p in paragraphs])
        
        # Save blob to disk (as per requirements)
        with open("data/raw_blob.txt", "w", encoding="utf-8") as f:
            f.write(blob)
            
        return blob
    except requests.RequestException as e:
        print(f"Error fetching article content from {url}: {e}")
        return None

# --- 3. Structurer ---
def structure_text_with_llm(text_blob: str, source_url: str):
    """Sends text to LLM and gets structured JSON back."""
    system_prompt = """
    You are an expert data analyst. Your task is to read the provided article text 
    and convert it into a structured JSON object. The JSON object must contain the 
    following keys: 'title' (string), 'summary' (a concise 2-3 sentence summary), 
    'sentiment' (string, must be one of 'Positive', 'Negative', or 'Neutral'), and 
    'key_takeaways' (an array of 3-5 string bullet points). Do not include any 
    explanatory text outside of the JSON object itself.
    """
    
    try:
        response = client.chat.completions.create(
            model=DEPLOYMENT_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Here is the article text:\n\n{text_blob}"}
            ],
            response_format={"type": "json_object"} # For OpenAI compatible models that support it
        )
        
        content = response.choices[0].message.content
        
        # Validate that the string is parseable JSON
        structured_data = json.loads(content)
        structured_data['source_url'] = source_url # Add the source URL
        return structured_data
        
    except Exception as e:
        print(f"Error processing text with LLM: {e}")
        return None

# --- 4. Loader ---
def get_supabase_client():
    """Initializes and returns a Supabase client."""
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    return create_client(url, key)

def upsert_to_supabase(db_client: Client, data: list):
    """Upserts data into the 'articles' table in Supabase."""
    if not data:
        print("No data to upload.")
        return
        
    df = pd.DataFrame(data)
    # Ensure key_takeaways is a JSON string for DB compatibility if needed
    # df['key_takeaways'] = df['key_takeaways'].apply(json.dumps)
    
    try:
        # Upsert based on the source_url to avoid duplicates
        db_client.table('articles').upsert(df.to_dict(orient='records'), on_conflict='source_url').execute()
        print(f"Successfully upserted {len(df)} records to Supabase.")
    except Exception as e:
        print(f"Error upserting to Supabase: {e}")

# --- Main Execution Logic ---
if __name__ == "__main__":
    if not os.path.exists('data'):
        os.makedirs('data')

    print("Fetching top stories from Hacker News...")
    article_urls = get_hacker_news_top_stories(limit=5)
    
    structured_articles = []
    for url in article_urls:
        print(f"Processing: {url}")
        text_content = extract_text_from_url(url)
        if text_content:
            structured_data = structure_text_with_llm(text_content, url)
            if structured_data:
                structured_articles.append(structured_data)
    
    if structured_articles:
        print("\nLoading data into Supabase...")
        supabase = get_supabase_client()
        upsert_to_supabase(supabase, structured_articles)
    
    print("\nPipeline execution finished.")
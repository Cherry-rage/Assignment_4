import streamlit as st
import pandas as pd
from supabase import create_client
import os

# --- Load secrets if running locally (Modal handles this in deployment) ---
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass # dotenv not needed in Modal environment

# --- Supabase Connection ---
@st.cache_resource
def init_connection():
    """Initializes a connection to Supabase. The resource is cached."""
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    return create_client(url, key)

supabase = init_connection()

# --- Data Fetching ---
@st.cache_data(ttl=600) # Cache data for 10 minutes
def fetch_data():
    """Fetches the latest articles from the Supabase table."""
    try:
        response = supabase.table('articles').select('*').order('created_at', desc=True).limit(25).execute()
        df = pd.DataFrame(response.data)
        return df
    except Exception as e:
        st.error(f"Failed to fetch data from Supabase: {e}")
        return pd.DataFrame()

# --- Streamlit UI ---
st.set_page_config(page_title="LLM-Powered Data Dashboard", layout="wide")

st.title("📰 AI-Analyzed News from Hacker News")
st.markdown("This dashboard displays articles scraped from Hacker News, processed by GPT-4o, and stored in Supabase.")

df = fetch_data()

if not df.empty:
    # --- Metrics ---
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Articles Analyzed", len(df))
    positive_count = df[df['sentiment'] == 'Positive'].shape[0]
    col2.metric("Positive Articles", f"{positive_count} ({positive_count/len(df):.0%})")
    negative_count = df[df['sentiment'] == 'Negative'].shape[0]
    col3.metric("Negative Articles", f"{negative_count} ({negative_count/len(df):.0%})")
    
    st.divider()

    # --- Visuals ---
    st.subheader("Sentiment Distribution")
    sentiment_counts = df['sentiment'].value_counts()
    st.bar_chart(sentiment_counts)
    
    st.divider()

    # --- Detailed Table View ---
    st.subheader("Latest Articles")
    
    for index, row in df.iterrows():
        st.markdown(f"### [{row['title']}]({row['source_url']})")
        st.markdown(f"**Sentiment:** `{row['sentiment']}`")
        
        with st.expander("Show Summary & Key Takeaways"):
            st.markdown("**Summary:**")
            st.write(row['summary'])
            
            st.markdown("**Key Takeaways:**")
            if isinstance(row['key_takeaways'], list):
                for takeaway in row['key_takeaways']:
                    st.markdown(f"- {takeaway}")
            else:
                st.write(row['key_takeaways']) # Fallback if not a list
        st.markdown("---")
else:
    st.warning("No data found. Please run the data collection script.")
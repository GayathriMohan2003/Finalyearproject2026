
import requests
from bs4 import BeautifulSoup
import json
import os

# --- Scraper ---
_news_cache = {"data": [], "timestamp": 0}

def scrape_livelaw():
    import time
    global _news_cache
    
    # Return cached data if fresh (less than 1 hour old)
    if _news_cache["data"] and (time.time() - _news_cache["timestamp"] < 3600):
        print("⚡ Using cached LiveLaw news")
        return _news_cache["data"]

    url = "https://www.livelaw.in/legal-news"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    }
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            news = []
            # Brute force search for links that look like news articles
            for a in soup.find_all('a', href=True):
                href = a['href']
                if '/news-updates/' in href or '/legal-news/' in href:
                    title = a.get_text(strip=True)
                    if len(title) > 30: # Likely a title
                        if not href.startswith('http'):
                            href = 'https://www.livelaw.in' + href
                        if {"title": title, "link": href} not in news:
                            news.append({"title": title, "link": href})
                if len(news) >= 5: break
            
            # Update cache
            if news:
                _news_cache = {"data": news, "timestamp": time.time()}
                print("✅ LiveLaw News Scraped & Cached")
                
            return news
    except Exception as e:
        print(f"Scraper error: {e}")
    
    # Return old cache if scrape fails
    return _news_cache.get("data", [])

# --- Wikipedia API ---
def get_wiki_definition(term):
    if not term: 
        print("⚠️ No term provided for Wikipedia lookup")
        return None
    
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{term.strip().replace(' ', '_')}"
    # Wikipedia REST API requires a User-Agent or it might return 403
    headers = {"User-Agent": "LegalAidChatbot/1.0 (contact@example.com)"}
    
    try:
        res = requests.get(url, headers=headers, timeout=5)
        if res.status_code == 200:
            data = res.json()
            result = {
                "title": data.get("title"),
                "extract": data.get("extract"),
                "url": data.get("content_urls", {}).get("desktop", {}).get("page")
            }
            print(f"✅ Wikipedia: Found definition for '{term}'")
            return result
        elif res.status_code == 404:
            print(f"⚠️ Wikipedia: No page found for '{term}'")
        else:
            print(f"⚠️ Wikipedia error: {res.status_code}")
    except requests.exceptions.Timeout:
        print(f"⚠️ Wikipedia: Request timeout for '{term}'")
    except requests.exceptions.RequestException as e:
        print(f"⚠️ Wikipedia network error: {e}")
    except Exception as e:
        print(f"❌ Wikipedia exception: {e}")
    
    return None

# --- Web Scraper for Lawyers ---
def search_lawyers_online(location):
    """
    Scrapes web search results to find lawyers in a specific location.
    Uses DuckDuckGo HTML (no API key needed).
    """
    print(f"🔎 Scraping web for lawyers in {location}...")
    query = f"Criminal defense lawyers in {location} Kerala contact number"
    url = "https://html.duckduckgo.com/html/"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://html.duckduckgo.com/"
    }
    
    payload = {'q': query}
    
    try:
        response = requests.get(url, params=payload, headers=headers, timeout=30)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            results = []
            
            # Find search results
            for result in soup.find_all('div', class_='result'):
                title_tag = result.find('a', class_='result__a')
                snippet_tag = result.find('a', class_='result__snippet')
                
                if title_tag and snippet_tag:
                    title = title_tag.get_text(strip=True)
                    snippet = snippet_tag.get_text(strip=True)
                    
                    # Basic extraction of phone numbers using Regex
                    import re
                    # Use non-capturing group (?:...) for the prefix so findall returns the full match
                    phone_pattern = r"(?:\+?91[\-\s]?)?[6789]\d{9}"  # Indian mobile numbers
                    phones = re.findall(phone_pattern, snippet + " " + title)
                    
                    if phones or "Lawyer" in title or "Advocate" in title:
                        clean_phone = "Contact via Web"
                        if phones:
                            # phones will be a list of strings now
                            clean_phone = phones[0]

                        # Clean up title
                        name = title.split('|')[0].split('-')[0].strip()
                        
                        results.append({
                            "name": name,
                            "location": location,
                            "phone": clean_phone,
                            "fields": ["Criminal Law (Web Result)"],
                            "source": "Web Search"
                        })
                
                if len(results) >= 4: break  # Limit to 4 results
            
            if results:
                print(f"✅ Found {len(results)} lawyers online")
                return results
            else:
                print("⚠️ No lawyers found via web scrape")
                
    except Exception as e:
        print(f"❌ Scraper error: {e}")
    
    return []

# --- Web Scraper for Police Stations ---
def search_police_stations_online(location):
    """
    Scrapes web search results to find police stations in a specific location.
    """
    print(f"🔎 Scraping web for police stations in {location}...")
    query = f"Police stations in {location} Kerala contact number"
    url = "https://html.duckduckgo.com/html/"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://html.duckduckgo.com/"
    }
    
    payload = {'q': query}
    
    try:
        response = requests.get(url, params=payload, headers=headers, timeout=30)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            results = []
            
            # Find search results
            for result in soup.find_all('div', class_='result'):
                title_tag = result.find('a', class_='result__a')
                snippet_tag = result.find('a', class_='result__snippet')
                
                if title_tag and snippet_tag:
                    title = title_tag.get_text(strip=True)
                    snippet = snippet_tag.get_text(strip=True)
                    
                    if "Station" in title or "Police" in title:
                        # Basic extraction of phone numbers using Regex
                        import re
                        # Use non-capturing group for prefix
                        phone_pattern = r"(?:\+?91[\-\s]?)?[0-9]\d{9,10}"  # Mobile or Landline
                        phones = re.findall(phone_pattern, snippet + " " + title)
                        
                        clean_phone = "Contact via Web"
                        if phones:
                            clean_phone = phones[0]

                        # Clean up title
                        name = title.split('|')[0].split('-')[0].strip()
                        
                        results.append({
                            "name": name,
                            "area": location,
                            "phone": clean_phone,
                            "source": "Web Search"
                        })
                
                if len(results) >= 3: break  # Limit to 3 results
            
            if results:
                print(f"✅ Found {len(results)} police stations online")
                return results
            else:
                print("⚠️ No police stations found via web scrape")
                
    except Exception as e:
        print(f"❌ Scraper error: {e}")
    
    return []

if __name__ == "__main__":
    print("Testing Scraper...")
    s_results = scrape_livelaw()
    print(f"Found {len(s_results)} news items")
    for r in s_results: print(f"- {r['title']}")

    print("\nTesting Wiki...")
    w_result = get_wiki_definition("Indian Penal Code")
    if w_result:
        print(f"Title: {w_result['title']}")
        print(f"Summary: {w_result['extract'][:100]}...")
    else:
        print("Wiki result is None")

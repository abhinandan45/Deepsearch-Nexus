import asyncio
import aiohttp
import requests
from bs4 import BeautifulSoup
import wikipedia
from typing import List, Dict
import re
import logging
from sentence_splitter import SentenceSplitter

logger = logging.getLogger(__name__)

# Initialize sentence splitter
splitter = SentenceSplitter(language='en')

class Document:
    def __init__(self, content: str, source: str, title: str = ""):
        self.content = content
        self.source = source
        self.title = title

async def fetch_url_content(session: aiohttp.ClientSession, url: str, timeout: int = 10) -> str:
    """
    Fetch and clean content from a URL
    """
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
            if response.status == 200:
                html = await response.text()
                return clean_html_content(html)
    except Exception as e:
        logger.warning(f"Failed to fetch {url}: {str(e)}")
    return ""

def clean_html_content(html: str) -> str:
    """
    Clean HTML content by removing scripts, styles, and irrelevant elements
    """
    try:
        soup = BeautifulSoup(html, 'html.parser')
        
        # Remove unwanted elements
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside']):
            element.decompose()
        
        # Get text content
        text = soup.get_text()
        
        # Clean up text
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = ' '.join(chunk for chunk in chunks if chunk)
        
        return text
    except Exception as e:
        logger.error(f"Error cleaning HTML: {str(e)}")
        return ""

async def duckduckgo_search(query: str, max_results: int = 10) -> List[Dict]:
    """
    Perform DuckDuckGo search and return results
    """
    try:
        # Using DuckDuckGo instant answer API
        url = "https://api.duckduckgo.com/"
        params = {
            "q": query,
            "format": "json",
            "no_html": "1",
            "skip_disambig": "1"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                results = []
                
                # Add instant answer if available
                if data.get('AbstractText'):
                    results.append({
                        'title': data.get('Heading', 'Instant Answer'),
                        'url': data.get('AbstractURL', ''),
                        'snippet': data.get('AbstractText', '')
                    })
                
                # Add related topics
                for topic in data.get('RelatedTopics', [])[:max_results]:
                    if 'Text' in topic and 'FirstURL' in topic:
                        results.append({
                            'title': topic['Text'].split(' - ')[0] if ' - ' in topic['Text'] else topic['Text'],
                            'url': topic['FirstURL'],
                            'snippet': topic['Text']
                        })
                
                return results[:max_results]
                
    except Exception as e:
        logger.error(f"DuckDuckGo search failed: {str(e)}")
        return []

async def wikipedia_search(query: str, sentences: int = 10) -> List[Dict]:
    """
    Search Wikipedia and return relevant content
    """
    try:
        # Search for pages
        search_results = wikipedia.search(query)
        if not search_results:
            return []
        
        results = []
        
        for page_title in search_results[:3]:  # Limit to top 3 results
            try:
                # Get page summary
                summary = wikipedia.summary(page_title, sentences=sentences)
                
                results.append({
                    'title': page_title,
                    'url': f"https://en.wikipedia.org/wiki/{page_title.replace(' ', '_')}",
                    'snippet': summary
                })
            except wikipedia.exceptions.DisambiguationError as e:
                # Handle disambiguation pages
                if e.options:
                    try:
                        summary = wikipedia.summary(e.options[0], sentences=sentences)
                        results.append({
                            'title': e.options[0],
                            'url': f"https://en.wikipedia.org/wiki/{e.options[0].replace(' ', '_')}",
                            'snippet': summary
                        })
                    except:
                        continue
            except Exception as e:
                logger.warning(f"Failed to get Wikipedia page {page_title}: {str(e)}")
                continue
        
        return results
        
    except Exception as e:
        logger.error(f"Wikipedia search failed: {str(e)}")
        return []

def chunk_text(text: str, max_sentences: int = 6, overlap: int = 1) -> List[str]:
    """
    Split text into meaningful chunks with sentence boundaries
    """
    try:
        sentences = splitter.split(text=text)
        
        chunks = []
        current_chunk = []
        
        for sentence in sentences:
            current_chunk.append(sentence)
            
            if len(current_chunk) >= max_sentences:
                chunks.append(' '.join(current_chunk))
                # Keep overlap for context
                current_chunk = current_chunk[-overlap:] if overlap > 0 else []
        
        # Add remaining sentences
        if current_chunk:
            chunks.append(' '.join(current_chunk))
        
        return chunks
        
    except Exception as e:
        logger.error(f"Error chunking text: {str(e)}")
        return [text[:1000]]  # Fallback: simple truncation

async def gather_documents(query: str) -> List[Document]:
    """
    Gather documents from multiple sources
    """
    documents = []
    
    # Search from multiple sources concurrently
    ddg_task = duckduckgo_search(query)
    wiki_task = wikipedia_search(query)
    
    ddg_results, wiki_results = await asyncio.gather(ddg_task, wiki_task)
    
    # Process DuckDuckGo results
    for result in ddg_results:
        if result.get('snippet'):
            doc = Document(
                content=result['snippet'],
                source=result['url'],
                title=result['title']
            )
            documents.append(doc)
    
    # Process Wikipedia results
    for result in wiki_results:
        if result.get('snippet'):
            doc = Document(
                content=result['snippet'],
                source=result['url'],
                title=result['title']
            )
            documents.append(doc)
    
    logger.info(f"Gathered {len(documents)} documents from {len(ddg_results)} DDG + {len(wiki_results)} Wiki results")
    return documents

def docs_to_chunks(documents: List[Document]) -> List[str]:
    """
    Convert documents to text chunks
    """
    chunks = []
    
    for doc in documents:
        # Add source information to content
        enhanced_content = f"Source: {doc.title}\nURL: {doc.source}\nContent: {doc.content}"
        
        # Split into chunks
        doc_chunks = chunk_text(enhanced_content)
        chunks.extend(doc_chunks)
    
    return chunks
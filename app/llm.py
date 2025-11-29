import aiohttp
import json
import logging
from typing import List, Dict, Tuple
import asyncio

logger = logging.getLogger(__name__)

class OpenRouterClient:
    def __init__(self):
        # DIRECT API KEY - No .env needed
        self.api_key = "sk-or-v1-3c41480d9f6377a7b07a342531144e07f3774bf8829a3b9e3ffd3f7b448ddc"
        self.base_url = "https://openrouter.ai/api/v1"
        self.model = "deepseek/deepseek-chat"
        
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://deepsearch-nexus.com",
            "X-Title": "DeepSearch Nexus"
        }
        logger.info("✅ OpenRouter Client initialized with DIRECT API key")
    
    async def generate_response(self, messages: List[Dict]) -> str:
        """
        Direct OpenRouter API call
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": 2000,
            "top_p": 0.9,
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload,
                    timeout=30
                ) as response:
                    
                    if response.status == 200:
                        data = await response.json()
                        return data["choices"][0]["message"]["content"]
                    else:
                        error_data = await response.text()
                        logger.error(f"OpenRouter API error: {response.status} - {error_data}")
                        raise Exception(f"API request failed: {response.status}")
                        
        except asyncio.TimeoutError:
            logger.error("OpenRouter API timeout")
            raise Exception("Request timeout - please try again")
        except Exception as e:
            logger.error(f"OpenRouter API error: {str(e)}")
            raise

# Global client instance
_client = None

def get_openrouter_client():
    global _client
    if _client is None:
        logger.info("🔄 Initializing OpenRouter Client...")
        _client = OpenRouterClient()
    return _client

def create_prompt(query: str, evidence_chunks: List[str], scores: List[float]) -> List[Dict]:
    """
    Create the prompt for evidence-based answering
    """
    # Prepare evidence with citations
    evidence_text = ""
    for i, (chunk, score) in enumerate(zip(evidence_chunks, scores), 1):
        evidence_text += f"[{i}] Confidence: {score:.3f}\n{chunk}\n\n"
    
    system_prompt = """You are DeepSearch Nexus, an expert AI research assistant. Your role is to provide accurate, evidence-based answers using the provided sources.

CRITICAL INSTRUCTIONS:
1. Base your answer STRICTLY on the provided evidence
2. Use citations like [1], [2], [3] for each piece of evidence
3. If sources contradict, acknowledge the contradictions
4. If evidence is insufficient, say so clearly
5. Keep answers concise but comprehensive
6. Include relevant details and context
7. Do not make up information not in the evidence
8. Structure your answer logically

Format your response as:
ANSWER: [Your comprehensive answer with citations]

SOURCES:
[1] Source description
[2] Source description..."""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user", 
            "content": f"""QUESTION: {query}

EVIDENCE:
{evidence_text}

Please provide an evidence-based answer to the question using the sources above. Cite each source appropriately."""
        }
    ]
    
    return messages

async def generate_answer(query: str, evidence_chunks: List[str], scores: List[float]) -> Tuple[str, List[Dict]]:
    """
    Generate answer with citations using Direct OpenRouter API
    """
    try:
        if not evidence_chunks:
            return "I couldn't find enough relevant information to answer this question based on current sources.", []
        
        client = get_openrouter_client()
        messages = create_prompt(query, evidence_chunks, scores)
        
        # Generate response using direct API
        answer_text = await client.generate_response(messages)
        
        # Parse answer and citations
        answer, citations = parse_response(answer_text, evidence_chunks, scores)
        
        logger.info(f"✅ Generated answer with {len(citations)} citations")
        return answer, citations
        
    except Exception as e:
        logger.error(f"❌ Error generating answer: {str(e)}")
        return f"Error generating answer: {str(e)}", []

def parse_response(response: str, evidence_chunks: List[str], scores: List[float]) -> Tuple[str, List[Dict]]:
    """
    Parse LLM response to extract answer and citations
    """
    try:
        # Extract answer part
        if "ANSWER:" in response:
            answer = response.split("ANSWER:")[1].split("SOURCES:")[0].strip()
        else:
            answer = response.split("SOURCES:")[0].strip() if "SOURCES:" in response else response
        
        # Extract and format citations
        citations = []
        for i, (chunk, score) in enumerate(zip(evidence_chunks, scores), 1):
            # Extract source information from chunk
            source_info = extract_source_info(chunk)
            
            citation = {
                "id": i,
                "content": chunk[:200] + "..." if len(chunk) > 200 else chunk,
                "confidence": round(float(score), 3),
                "source": source_info.get("source", "Unknown"),
                "title": source_info.get("title", "Unknown")
            }
            citations.append(citation)
        
        return answer, citations
        
    except Exception as e:
        logger.error(f"Error parsing response: {str(e)}")
        return response, []

def extract_source_info(chunk: str) -> Dict:
    """
    Extract source information from chunk
    """
    try:
        source_info = {"title": "Unknown", "source": "Unknown"}
        
        lines = chunk.split('\n')
        for line in lines:
            if line.startswith('Source:'):
                source_info['title'] = line.replace('Source:', '').strip()
            elif line.startswith('URL:'):
                source_info['source'] = line.replace('URL:', '').strip()
        
        return source_info
    except:
        return {"title": "Unknown", "source": "Unknown"}
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
import logging
from typing import List
import os

logger = logging.getLogger(__name__)

# Global model instance
_model = None

def get_embedding_model(model_name: str = "all-MiniLM-L6-v2"):
    """
    Get or create the embedding model instance
    """
    global _model
    if _model is None:
        logger.info(f"Loading embedding model: {model_name}")
        _model = SentenceTransformer(model_name)
    return _model

def embed_texts(texts: List[str], model_name: str = "all-MiniLM-L6-v2") -> np.ndarray:
    """
    Generate embeddings for a list of texts
    """
    try:
        model = get_embedding_model(model_name)
        
        # Handle empty input
        if not texts:
            return np.array([])
        
        # Generate embeddings
        embeddings = model.encode(texts, convert_to_numpy=True)
        
        # Normalize embeddings for cosine similarity
        faiss.normalize_L2(embeddings)
        
        logger.info(f"Generated embeddings for {len(texts)} texts, shape: {embeddings.shape}")
        return embeddings
        
    except Exception as e:
        logger.error(f"Error generating embeddings: {str(e)}")
        raise

def build_faiss_index(embeddings: np.ndarray) -> faiss.Index:
    """
    Build FAISS index from embeddings
    """
    try:
        if embeddings.size == 0:
            raise ValueError("No embeddings to index")
        
        # Get embedding dimension
        dimension = embeddings.shape[1]
        
        # Create FAISS index (Inner Product for cosine similarity)
        index = faiss.IndexFlatIP(dimension)
        
        # Add embeddings to index
        index.add(embeddings)
        
        logger.info(f"Built FAISS index with {index.ntotal} vectors")
        return index
        
    except Exception as e:
        logger.error(f"Error building FAISS index: {str(e)}")
        raise

def retrieve_top_k(index: faiss.Index, query_embedding: np.ndarray, k: int = 5) -> tuple:
    """
    Retrieve top-k most similar chunks
    """
    try:
        # Ensure k is valid
        if k <= 0:
            k = 5
        
        # Ensure query embedding is 2D
        if len(query_embedding.shape) == 1:
            query_embedding = query_embedding.reshape(1, -1)
        
        # Normalize query embedding
        faiss.normalize_L2(query_embedding)
        
        # Search
        scores, indices = index.search(query_embedding, k)
        
        # Filter out invalid indices
        valid_mask = indices[0] != -1
        valid_indices = indices[0][valid_mask]
        valid_scores = scores[0][valid_mask]
        
        logger.info(f"Retrieved {len(valid_indices)} results (requested: {k})")
        return valid_indices, valid_scores
        
    except Exception as e:
        logger.error(f"Error in retrieval: {str(e)}")
        return np.array([]), np.array([])
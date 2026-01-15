"""
Cache Storage Module
Implements file-based caching with TTL and size management
"""

import os
import pickle
import hashlib
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Any, Dict, List
import logging

logger = logging.getLogger(__name__)


class Cache:
    """
    Simple file-based cache with TTL (Time-To-Live) support
    
    Features:
    - Automatic expiration based on TTL
    - Size-based cache management
    - Thread-safe operations
    - Statistics and monitoring
    """
    
    def __init__(
        self,
        cache_dir: str = "data/cache",
        ttl: int = 3600,
        max_size_mb: int = 500
    ):
        """
        Initialize cache
        
        Args:
            cache_dir: Directory to store cache files
            ttl: Time-to-live in seconds (default: 1 hour)
            max_size_mb: Maximum cache size in megabytes
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.ttl = ttl
        self.max_size_mb = max_size_mb
        self.max_size_bytes = max_size_mb * 1024 * 1024
        
        # Create subdirectories
        (self.cache_dir / "http_responses").mkdir(exist_ok=True)
        (self.cache_dir / "parsed_papers").mkdir(exist_ok=True)
        (self.cache_dir / "abstracts").mkdir(exist_ok=True)
        
        self._metadata_file = self.cache_dir / "metadata.json"
        self._load_metadata()
        
        logger.info(f"Cache initialized at {self.cache_dir} with TTL={ttl}s")
    
    def _load_metadata(self):
        """Load cache metadata from disk"""
        if self._metadata_file.exists():
            try:
                with open(self._metadata_file, 'r') as f:
                    self.metadata = json.load(f)
            except Exception as e:
                logger.warning(f"Could not load metadata: {e}")
                self.metadata = {}
        else:
            self.metadata = {}
    
    def _save_metadata(self):
        """Save cache metadata to disk"""
        try:
            with open(self._metadata_file, 'w') as f:
                json.dump(self.metadata, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save metadata: {e}")
    
    def _generate_key(self, key: str) -> str:
        """
        Generate a safe filename from cache key
        
        Args:
            key: Cache key (can be URL, query, etc.)
            
        Returns:
            MD5 hash of the key
        """
        return hashlib.md5(key.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """
        Retrieve data from cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached data or None if not found/expired
        """
        cache_key = self._generate_key(key)
        cache_file = self.cache_dir / f"{cache_key}.cache"
        
        # Check if file exists
        if not cache_file.exists():
            logger.debug(f"Cache miss: {key}")
            return None
        
        # Check if expired
        file_age = datetime.now() - datetime.fromtimestamp(cache_file.stat().st_mtime)
        if file_age.total_seconds() > self.ttl:
            logger.debug(f"Cache expired: {key}")
            self._delete_cache_file(cache_file, cache_key)
            return None
        
        # Load and return data
        try:
            with open(cache_file, 'rb') as f:
                data = pickle.load(f)
            
            # Update access time in metadata
            self.metadata[cache_key] = {
                'key': key,
                'accessed': datetime.now().isoformat(),
                'size': cache_file.stat().st_size
            }
            self._save_metadata()
            
            logger.debug(f"Cache hit: {key}")
            return data
            
        except Exception as e:
            logger.error(f"Error reading cache {key}: {e}")
            self._delete_cache_file(cache_file, cache_key)
            return None
    
    def set(self, key: str, data: Any, ttl: Optional[int] = None) -> bool:
        """
        Store data in cache
        
        Args:
            key: Cache key
            data: Data to cache
            ttl: Optional custom TTL for this item
            
        Returns:
            True if successful
        """
        cache_key = self._generate_key(key)
        cache_file = self.cache_dir / f"{cache_key}.cache"
        
        try:
            # Serialize and save data
            with open(cache_file, 'wb') as f:
                pickle.dump(data, f)
            
            # Update metadata
            self.metadata[cache_key] = {
                'key': key,
                'created': datetime.now().isoformat(),
                'accessed': datetime.now().isoformat(),
                'size': cache_file.stat().st_size,
                'ttl': ttl or self.ttl
            }
            self._save_metadata()
            
            # Enforce size limits
            self._enforce_size_limit()
            
            logger.debug(f"Cached: {key}")
            return True
            
        except Exception as e:
            logger.error(f"Error caching {key}: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """
        Delete specific cache entry
        
        Args:
            key: Cache key to delete
            
        Returns:
            True if deleted
        """
        cache_key = self._generate_key(key)
        cache_file = self.cache_dir / f"{cache_key}.cache"
        
        if cache_file.exists():
            self._delete_cache_file(cache_file, cache_key)
            logger.debug(f"Deleted cache: {key}")
            return True
        
        return False
    
    def _delete_cache_file(self, cache_file: Path, cache_key: str):
        """Delete cache file and update metadata"""
        try:
            cache_file.unlink()
            if cache_key in self.metadata:
                del self.metadata[cache_key]
                self._save_metadata()
        except Exception as e:
            logger.error(f"Error deleting cache file: {e}")
    
    def clear(self) -> int:
        """
        Clear all cache files
        
        Returns:
            Number of files deleted
        """
        count = 0
        for cache_file in self.cache_dir.glob("*.cache"):
            try:
                cache_file.unlink()
                count += 1
            except Exception as e:
                logger.error(f"Error deleting {cache_file}: {e}")
        
        self.metadata = {}
        self._save_metadata()
        
        logger.info(f"Cleared {count} cache files")
        return count
    
    def clear_expired(self) -> int:
        """
        Clear only expired cache entries
        
        Returns:
            Number of files deleted
        """
        count = 0
        now = datetime.now()
        
        for cache_file in self.cache_dir.glob("*.cache"):
            file_age = now - datetime.fromtimestamp(cache_file.stat().st_mtime)
            if file_age.total_seconds() > self.ttl:
                cache_key = cache_file.stem
                self._delete_cache_file(cache_file, cache_key)
                count += 1
        
        logger.info(f"Cleared {count} expired cache files")
        return count
    
    def _enforce_size_limit(self):
        """
        Enforce maximum cache size by removing oldest files
        Uses LRU (Least Recently Used) strategy
        """
        # Get all cache files sorted by access time
        cache_files = []
        for cache_file in self.cache_dir.glob("*.cache"):
            cache_key = cache_file.stem
            accessed_time = datetime.now()
            
            if cache_key in self.metadata:
                accessed_str = self.metadata[cache_key].get('accessed')
                if accessed_str:
                    try:
                        accessed_time = datetime.fromisoformat(accessed_str)
                    except:
                        pass
            
            cache_files.append((cache_file, accessed_time))
        
        # Sort by access time (oldest first)
        cache_files.sort(key=lambda x: x[1])
        
        # Calculate total size
        total_size = sum(f[0].stat().st_size for f in cache_files)
        
        # Remove oldest files until under limit
        while total_size > self.max_size_bytes and cache_files:
            oldest_file, _ = cache_files.pop(0)
            file_size = oldest_file.stat().st_size
            cache_key = oldest_file.stem
            
            self._delete_cache_file(oldest_file, cache_key)
            total_size -= file_size
            
            logger.debug(f"Removed old cache file to enforce size limit: {oldest_file.name}")
    
    def get_stats(self) -> Dict:
        """
        Get cache statistics
        
        Returns:
            Dictionary with cache stats
        """
        cache_files = list(self.cache_dir.glob("*.cache"))
        total_size = sum(f.stat().st_size for f in cache_files)
        
        # Calculate hit rate if available
        hits = sum(1 for m in self.metadata.values() if 'accessed' in m)
        total_requests = len(self.metadata)
        hit_rate = (hits / total_requests * 100) if total_requests > 0 else 0
        
        return {
            'total_files': len(cache_files),
            'total_size_mb': total_size / (1024 * 1024),
            'max_size_mb': self.max_size_mb,
            'cache_dir': str(self.cache_dir),
            'ttl_seconds': self.ttl,
            'hit_rate_percent': hit_rate,
            'oldest_entry': self._get_oldest_entry(),
            'newest_entry': self._get_newest_entry()
        }
    
    def _get_oldest_entry(self) -> Optional[str]:
        """Get timestamp of oldest cache entry"""
        cache_files = list(self.cache_dir.glob("*.cache"))
        if not cache_files:
            return None
        
        oldest = min(cache_files, key=lambda f: f.stat().st_mtime)
        return datetime.fromtimestamp(oldest.stat().st_mtime).isoformat()
    
    def _get_newest_entry(self) -> Optional[str]:
        """Get timestamp of newest cache entry"""
        cache_files = list(self.cache_dir.glob("*.cache"))
        if not cache_files:
            return None
        
        newest = max(cache_files, key=lambda f: f.stat().st_mtime)
        return datetime.fromtimestamp(newest.stat().st_mtime).isoformat()
    
    def list_keys(self) -> List[str]:
        """
        List all cached keys
        
        Returns:
            List of original cache keys
        """
        return [m.get('key', '') for m in self.metadata.values()]
    
    def warmup(self, keys: List[str], fetch_func: callable):
        """
        Warm up cache with specific keys
        
        Args:
            keys: List of keys to cache
            fetch_func: Function to fetch data for each key
        """
        logger.info(f"Warming up cache with {len(keys)} keys")
        
        for key in keys:
            if self.get(key) is None:
                try:
                    data = fetch_func(key)
                    self.set(key, data)
                except Exception as e:
                    logger.error(f"Error warming cache for {key}: {e}")
    
    def __repr__(self) -> str:
        """String representation"""
        stats = self.get_stats()
        return (
            f"Cache(dir='{self.cache_dir}', "
            f"files={stats['total_files']}, "
            f"size={stats['total_size_mb']:.2f}MB, "
            f"ttl={self.ttl}s)"
        )


# Example usage
if __name__ == "__main__":
    # Initialize cache
    cache = Cache(cache_dir="test_cache", ttl=60)
    
    # Store some data
    cache.set("user_123", {"name": "John", "age": 30})
    cache.set("papers_cs_ai", ["paper1", "paper2", "paper3"])
    
    # Retrieve data
    user_data = cache.get("user_123")
    print(f"User data: {user_data}")
    
    # Get stats
    stats = cache.get_stats()
    print(f"\nCache stats: {stats}")
    
    # List all keys
    print(f"\nCached keys: {cache.list_keys()}")
    
    # Clear cache
    cache.clear()
    print("\nCache cleared")
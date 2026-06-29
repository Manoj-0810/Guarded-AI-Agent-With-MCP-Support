import logging
from redis.asyncio import Redis

logger = logging.getLogger(__name__)

class TokenBudgetService:
    def __init__(self, redis: Redis):
        self.redis = redis

    def _get_key(self, conversation_id: str) -> str:
        return f"token_budget:{conversation_id}"

    async def get_tokens(self, conversation_id: str) -> int:
        """Retrieves current token count for a conversation."""
        val = await self.redis.get(self._get_key(conversation_id))
        if val is None:
            return 0
        return int(val)

    async def increment_tokens(self, conversation_id: str, count: int) -> int:
        """Increments conversation token usage and returns updated total."""
        key = self._get_key(conversation_id)
        new_total = await self.redis.incrby(key, count)
        # Keep token counts in memory for 24 hours
        await self.redis.expire(key, 86400)
        logger.info(f"Incremented tokens for {conversation_id} by {count}. New total: {new_total}")
        return new_total

    async def reset_tokens(self, conversation_id: str):
        """Resets token usage counter to 0."""
        await self.redis.delete(self._get_key(conversation_id))
        logger.info(f"Reset token budget for {conversation_id}")

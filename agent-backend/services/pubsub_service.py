import json
import logging
import asyncio
from datetime import datetime
from typing import Callable, Coroutine
from redis.asyncio import Redis
from policy.engine import PolicyEngine

logger = logging.getLogger(__name__)

POLICY_UPDATES_CHANNEL = "armoriq.policy.updates"

async def publish_policy_update(redis: Redis, event: dict):
    """Publishes a policy update event to Redis Pub/Sub."""
    try:
        await redis.publish(POLICY_UPDATES_CHANNEL, json.dumps(event))
        logger.info(f"Published policy update to channel {POLICY_UPDATES_CHANNEL}: {event}")
    except Exception as e:
        logger.error(f"Failed to publish policy update: {e}")

async def subscribe_policy_updates(
    policy_engine: PolicyEngine, 
    redis: Redis, 
    ws_broadcast: Callable[[dict], Coroutine[None, None, None]]
):
    """
    Subscribes to the policy update channel.
    Reloads the policy engine and broadcasts a policy_reloaded event to the WS subscribers.
    """
    pubsub = redis.pubsub()
    await pubsub.subscribe(POLICY_UPDATES_CHANNEL)
    logger.info(f"Subscribed to Redis channel {POLICY_UPDATES_CHANNEL}")
    
    try:
        async for message in pubsub.listen():
            if message["type"] == "message":
                logger.info(f"Received policy update message: {message['data']}")
                # Reload rules
                await policy_engine.reload_rules()
                # Broadcast reload to frontend
                await ws_broadcast({
                    "event": "policy_reloaded",
                    "timestamp": datetime.utcnow().isoformat()
                })
    except asyncio.CancelledError:
        logger.info("Policy update subscription cancelled.")
    except Exception as e:
        logger.error(f"Error in policy update subscription listener: {e}", exc_info=True)
    finally:
        await pubsub.unsubscribe(POLICY_UPDATES_CHANNEL)
        await pubsub.close()

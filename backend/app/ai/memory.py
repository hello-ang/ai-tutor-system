"""
对话记忆管理 - 短期上下文 + 长期画像
"""

from collections import OrderedDict
from typing import Optional
from langchain_core.messages import HumanMessage, AIMessage
from app.core.database import database, ai_conversations_table


class ConversationMemory:
    """对话记忆管理器（LRU 缓存，避免长期运行内存泄漏）"""

    def __init__(self, max_history: int = 20, max_cache_size: int = 100):
        self.max_history = max_history
        self.max_cache_size = max_cache_size
        # LRU 缓存：conversation_id -> messages
        self._cache: OrderedDict[str, list] = OrderedDict()

    async def get_history(self, conversation_id: str, user_id: int) -> list:
        """获取对话历史（缓存优先，回退到数据库）"""
        cache_key = f"{user_id}:{conversation_id}"

        if cache_key in self._cache:
            # 命中缓存，标记为最近使用
            self._cache.move_to_end(cache_key)
            return self._cache[cache_key]

        # 从数据库加载
        rows = await database.fetch_all(
            ai_conversations_table.select()
            .where(ai_conversations_table.c.user_id == user_id)
            .where(ai_conversations_table.c.conversation_type == conversation_id)
            .order_by(ai_conversations_table.c.created_at.desc())
            .limit(self.max_history)
        )

        messages = []
        for row in reversed(rows):
            messages.append(HumanMessage(content=row["user_message"]))
            messages.append(AIMessage(content=row["ai_response"]))

        self._set_cache(cache_key, messages)
        return messages

    async def save_exchange(
        self,
        conversation_id: str,
        user_id: int,
        user_message: str,
        ai_response: str,
        context_data: str = None,
    ):
        """保存一轮对话"""
        await database.execute(
            ai_conversations_table.insert().values(
                user_id=user_id,
                conversation_type=conversation_id,
                user_message=user_message,
                ai_response=ai_response,
                context_data=context_data,
            )
        )

        # 更新缓存
        cache_key = f"{user_id}:{conversation_id}"
        if cache_key not in self._cache:
            self._set_cache(cache_key, [])

        self._cache[cache_key].append(HumanMessage(content=user_message))
        self._cache[cache_key].append(AIMessage(content=ai_response))

        # 限制单会话消息数
        if len(self._cache[cache_key]) > self.max_history * 2:
            self._cache[cache_key] = self._cache[cache_key][-self.max_history * 2:]

    def _set_cache(self, key: str, value: list):
        """写入缓存并执行 LRU 淘汰"""
        self._cache[key] = value
        self._cache.move_to_end(key)
        # 超过最大缓存数时淘汰最久未使用的会话
        while len(self._cache) > self.max_cache_size:
            self._cache.popitem(last=False)

    def clear_cache(self, conversation_id: str = None, user_id: int = None):
        """清除缓存"""
        if conversation_id and user_id:
            cache_key = f"{user_id}:{conversation_id}"
            self._cache.pop(cache_key, None)
        else:
            self._cache.clear()


# 全局实例
conversation_memory = ConversationMemory()

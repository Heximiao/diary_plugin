#!/usr/bin/env python3
"""
日记插件专用消息读取器
负责从数据库中安全读取聊天记录，不对数据库进行任何修改
"""

import sqlite3
import datetime
import time
import json
import os  # 新增导入 os 模块
from typing import List, Dict, Any, Optional, Tuple
from src.config.config import global_config
from src.plugin_system.apis import get_logger

logger = get_logger("DiaryMessageReader")

class DiaryMessageReader:
    """日记插件专用的消息读取器"""
    
    def __init__(self):
        # 从全局配置获取数据库路径，提供默认值
        self.db_path = getattr(global_config, 'database_path', "data/MaiBot.db")
        self.bot_qq_account = str(global_config.bot.qq_account)
        self.bot_nickname = global_config.bot.nickname
        self.bot_alias_names = global_config.bot.alias_names or []
        
        # 检查数据库文件是否存在
        if not os.path.exists(self.db_path):
            logger.warning(f"数据库文件不存在: {self.db_path}")
        
        logger.info(f"初始化消息读取器 - Bot QQ: {self.bot_qq_account}, 昵称: {self.bot_nickname}, 数据库: {self.db_path}")
        logger.info(f"Bot别名: {self.bot_alias_names}")
    
    def _is_bot_message(self, user_id: str, nickname: str = "") -> bool:
        """
        判断是否为机器人消息
        主要标识符：user_id == bot_qq_account
        副标识符：nickname 匹配 bot_nickname 或 alias_names
        """
        # 主要标识符：QQ号匹配
        if user_id == self.bot_qq_account:
            return True
        
        # 副标识符：昵称匹配（作为备用识别方式）
        if nickname:
            if nickname == self.bot_nickname:
                return True
            if nickname in self.bot_alias_names:
                return True
        
        return False
    
    
    def _execute_query(self, query: str, params: tuple = ()) -> List[Dict[str, Any]]:
        """
        安全执行数据库查询（只读）
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row  # 使结果可以通过列名访问
                cursor = conn.cursor()
                cursor.execute(query, params)
                
                # 将结果转换为字典列表
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
                
        except Exception as e:
            logger.error(f"数据库查询失败: {e}")
            return [] # 修复：确保在查询失败时返回空列表
    
    def _get_action_records_by_time(
        self, 
        chat_id: str, 
        start_time: float, 
        end_time: float
    ) -> List[Dict[str, Any]]:
        """
        获取指定聊天在指定时间范围内的动作记录，并转换为消息格式
        """
        query = """
        SELECT time, action_data, action_prompt_display, chat_id
        FROM action_records 
        WHERE chat_id = ? AND time >= ? AND time <= ?
        ORDER BY time ASC
        """
        
        records = self._execute_query(query, (chat_id, start_time, end_time))
        
        formatted_messages = []
        for rec in records:
            content = rec.get('action_prompt_display')
            if not content:
                # 如果 action_prompt_display 为空，尝试从 action_data 解析
                try:
                    action_data_json = json.loads(rec.get('action_data', '{}'))
                    content = action_data_json.get('text') or action_data_json.get('content')
                except json.JSONDecodeError:
                    content = None # 解析失败
            
            if content and content.strip():
                formatted_messages.append({
                    'user_id': self.bot_qq_account,
                    'user_nickname': self.bot_nickname,
                    'processed_plain_text': content,
                    'time': rec.get('time'),
                    'interest_value': 0.0, # 动作记录默认兴趣值为0
                    'chat_id': rec.get('chat_id')
                })
        
        return formatted_messages

    def get_chat_messages_by_time(
        self, 
        chat_id: str, 
        start_time: float, 
        end_time: float,
        include_bot: bool = True,
        min_interest_value: float = 0.0
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        获取指定聊天在指定时间范围内的消息 (包括用户消息和机器人动作记录)
        
        Args:
            chat_id: 聊天ID
            start_time: 开始时间戳
            end_time: 结束时间戳
            include_bot: 是否包含机器人消息
            min_interest_value: 最小兴趣值阈值
            
        Returns:
            Tuple[用户消息列表, 机器人消息列表]
        """
        # 1. 获取所有消息（包括Bot消息）- 不再依赖action_records
        all_msg_query = """
        SELECT user_id, user_nickname, processed_plain_text, time, interest_value, chat_id
        FROM messages
        WHERE chat_id = ? AND time >= ? AND time <= ?
        ORDER BY time ASC
        """
        all_raw_messages = self._execute_query(all_msg_query, (chat_id, start_time, end_time))
        
        
        
        user_messages = []
        bot_messages = []
        
        for msg in all_raw_messages:
            # 分类消息
            user_id = str(msg.get('user_id', ''))
            nickname = msg.get('user_nickname', '')
            
            # 先判断是否为Bot消息
            is_bot = self._is_bot_message(user_id, nickname)
            
            # 过滤空消息
            content = msg.get('processed_plain_text', '').strip()
            if not content:
                logger.debug(f"消息因内容为空被过滤: user_id={user_id}")
                continue
            
            # 分类到对应列表
            if is_bot:
                if include_bot:
                    bot_messages.append(msg)
                    logger.debug(f"Bot消息已添加: {content[:20]}...")
                else:
                    logger.debug(f"Bot消息被跳过(include_bot=False): {content[:20]}...")
            else:
                user_messages.append(msg)
                logger.debug(f"用户消息已添加: {nickname}: {content[:20]}...")
        
        
        return user_messages, bot_messages
    
    def get_all_active_chats_by_time(
        self, 
        start_time: float, 
        end_time: float,
        min_messages_per_chat: int = 3
    ) -> List[str]:
        """
        获取指定时间范围内活跃的聊天ID列表
        
        Args:
            start_time: 开始时间戳
            end_time: 结束时间戳
            min_messages_per_chat: 每个聊天的最少消息数量
            
        Returns:
            活跃聊天ID列表
        """
        # 只从messages表查询活跃聊天
        query = """
        SELECT chat_id, COUNT(*) as message_count
        FROM messages
        WHERE time >= ? AND time <= ?
        GROUP BY chat_id
        HAVING COUNT(*) >= ?
        ORDER BY COUNT(*) DESC
        """
        
        results = self._execute_query(query, (start_time, end_time, min_messages_per_chat))
        chat_ids = [row['chat_id'] for row in results]
        
        logger.info(f"找到 {len(chat_ids)} 个活跃聊天 (仅基于messages表)")
        return chat_ids
    
    def get_messages_by_date_range(
        self, 
        date: str, 
        end_hour: int = None, 
        end_minute: int = None,
        target_chats: List[str] = None,
        include_bot: bool = True,
        min_interest_value: float = 0.0
    ) -> Dict[str, Dict[str, List[Dict[str, Any]]]]:
        """
        获取指定日期范围内的消息，按聊天分组
        
        Args:
            date: 日期字符串 (YYYY-MM-DD)
            end_hour: 结束小时（用于定时任务）
            end_minute: 结束分钟（用于定时任务）
            target_chats: 目标聊天列表，为空则获取所有活跃聊天
            include_bot: 是否包含机器人消息
            min_interest_value: 最小兴趣值阈值
            
        Returns:
            {
                chat_id: {
                    'user_messages': [...],
                    'bot_messages': [...],
                    'all_messages': [...]  # 按时间排序的所有消息
                }
            }
        """
        try:
            # 解析日期
            date_obj = datetime.datetime.strptime(date, "%Y-%m-%d")
            start_time = date_obj.timestamp()
            
            # 计算结束时间
            if end_hour is not None and end_minute is not None:
                # 定时任务：使用指定的结束时间
                end_time = date_obj.replace(hour=end_hour, minute=end_minute, second=0).timestamp()
            else:
                # 手动命令：使用当前时间或整天
                current_time = datetime.datetime.now()
                if current_time.strftime("%Y-%m-%d") == date:
                    # 如果是今天，使用当前时间
                    end_time = current_time.timestamp()
                else:
                    # 如果是其他日期，使用整天
                    end_time = (date_obj + datetime.timedelta(days=1)).timestamp()
            
            logger.info(f"获取消息范围: {date} {datetime.datetime.fromtimestamp(start_time).strftime('%H:%M:%S')} - {datetime.datetime.fromtimestamp(end_time).strftime('%H:%M:%S')}")
            
            # 获取目标聊天列表
            if target_chats:
                chat_ids = target_chats
            else:
                chat_ids = self.get_all_active_chats_by_time(start_time, end_time)
            
            # 按聊天获取消息
            result = {}
            total_user_messages = 0
            total_bot_messages = 0
            
            for chat_id in chat_ids:
                user_messages, bot_messages = self.get_chat_messages_by_time(
                    chat_id, start_time, end_time, include_bot, min_interest_value
                )
                
                if user_messages or bot_messages:
                    # 合并并按时间排序
                    all_messages = user_messages + bot_messages
                    all_messages.sort(key=lambda x: x.get('time', 0))
                    
                    result[chat_id] = {
                        'user_messages': user_messages,
                        'bot_messages': bot_messages,
                        'all_messages': all_messages
                    }
                    
                    total_user_messages += len(user_messages)
                    total_bot_messages += len(bot_messages)
            
            
            
            return result
            
        except Exception as e:
            logger.error(f"获取消息失败: {e}")
            return {}
    
    def get_chat_info(self, chat_id: str) -> Dict[str, Any]:
        """
        获取聊天基本信息 (现在也考虑动作记录)
        """
        query = """
        SELECT chat_id, time FROM messages WHERE chat_id = ?
        UNION ALL
        SELECT chat_id, time FROM action_records WHERE chat_id = ?
        ORDER BY time ASC
        """
        
        results = self._execute_query(query, (chat_id, chat_id))
        
        if results:
            first_message_time = results[0]['time']
            last_message_time = results[-1]['time']
            total_messages = len(results)
            
            info = {
                'chat_id': chat_id,
                'total_messages': total_messages,
                'first_message_time': first_message_time,
                'last_message_time': last_message_time,
                'first_message_date': datetime.datetime.fromtimestamp(first_message_time).strftime('%Y-%m-%d %H:%M:%S'),
                'last_message_date': datetime.datetime.fromtimestamp(last_message_time).strftime('%Y-%m-%d %H:%M:%S')
            }
            return info
        return {}
    
    def test_bot_identification(self) -> Dict[str, Any]:
        """
        测试机器人消息识别功能 (现在也考虑动作记录)
        """
        # 获取最近7天的所有消息和动作记录
        week_ago = time.time() - 7 * 24 * 3600
        
        query_messages = """
        SELECT user_id, user_nickname, COUNT(*) as message_count
        FROM messages 
        WHERE time >= ?
        GROUP BY user_id, user_nickname
        """
        messages_stats = self._execute_query(query_messages, (week_ago,))
        
        query_actions = """
        SELECT chat_id, COUNT(*) as action_count
        FROM action_records
        WHERE time >= ?
        GROUP BY chat_id
        """
        actions_stats = self._execute_query(query_actions, (week_ago,))
        
        # 合并统计结果
        user_message_counts = {} # { (user_id, nickname): count }
        for row in messages_stats:
            key = (str(row['user_id']), row['user_nickname'])
            user_message_counts[key] = user_message_counts.get(key, 0) + row['message_count']
        
        # 假设 action_records 都是 MaiBot 自己的消息
        bot_key = (self.bot_qq_account, self.bot_nickname)
        for row in actions_stats:
            user_message_counts[bot_key] = user_message_counts.get(bot_key, 0) + row['action_count']
            
        # 转换为列表并排序
        user_stats = []
        for (user_id, nickname), count in user_message_counts.items():
            is_bot = self._is_bot_message(user_id, nickname)
            user_stats.append({
                'user_id': user_id,
                'nickname': nickname,
                'message_count': count,
                'is_identified_as_bot': is_bot
            })
        
        user_stats.sort(key=lambda x: x['message_count'], reverse=True)
        
        # 提取 identified_bot_users
        identified_bot_users = [u for u in user_stats if u['is_identified_as_bot']]
        
        # 只返回前10个用户进行展示
        top_users_display = user_stats[:10]
        
        return {
            'bot_qq_account': self.bot_qq_account,
            'bot_nickname': self.bot_nickname,
            'bot_alias_names': self.bot_alias_names,
            'identified_bot_users': identified_bot_users,
            'top_users': top_users_display
        }
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - AI服务API
"""

from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import json
import asyncio
import logging
from openai import AsyncOpenAI
import openai
import sqlalchemy as sa
import pydantic
from datetime import datetime

from app.core.database import database, ai_conversations_table, users_table
from app.models.schemas import ResponseModel, LessonPlanResponse
from app.utils.security import get_current_user_id, get_current_user_with_role
from app.core.config import settings

router = APIRouter()

logger = logging.getLogger(__name__)

# AI - DeepSeek 模型列表
AVAILABLE_MODELS = [
    {
        "id": "deepseek-chat",
        "provider": "deepseek",
        "name": "DeepSeek-V3",
        "description": "DeepSeek 通用对话模型",
        "features": ["对话", "问答", "写作", "编程", "翻译"]
    },
    {
        "id": "deepseek-reasoner",
        "provider": "deepseek",
        "name": "DeepSeek-R1 (推理模型)",
        "description": "DeepSeek 深度推理模型",
        "features": ["数学推理", "逻辑分析", "代码生成", "复杂问题求解"]
    }
]


# Pydantic 请求模型
class ChatMessage(BaseModel):
    role: str  # user, assistant, system
    content: str

class ChatRequest(BaseModel):
    message: Optional[str] = None  # 单条消息
    messages: Optional[List[ChatMessage]] = None  # 多轮对话
    context: Optional[str] = None
    conversation_id: Optional[str] = None
    model: Optional[str] = None  # 指定模型
    stream: Optional[bool] = False  # 是否流式输出

class ChatResponse(BaseModel):
    response: str
    conversation_id: str
    timestamp: datetime

class LessonPlanRequest(BaseModel):
    subject: str
    topic: str
    grade_level: str = ""
    duration: int = 90  # 课时（分钟）
    learning_objectives: Optional[List[str]] = None

class AssignmentGradingRequest(BaseModel):
    assignment_content: str  # 作业题目
    student_answer: str      # 学生答案
    subject: str            # 学科
    total_score: int = 100  # 总分

class KnowledgeExtractionRequest(BaseModel):
    content: str            # 学习内容
    subject: str            # 学科
    difficulty_level: str = "medium"  # 难度

class StudyPlanRequest(BaseModel):
    student_level: str      # 学生水平
    target_goals: List[str] # 学习目标
    subject: str           # 学科
    duration_weeks: int = 4 # 计划周数

class QuestionGenerationRequest(BaseModel):
    topic: str             # 题目主题
    question_type: str     # 题型
    difficulty: str        # 难度
    count: int = 5         # 题目数量


class AIService:
    """AI - """
    
    def __init__(self):
        """AI"""
        self.provider = settings.AI_PROVIDER
        
        if self.provider == "openrouter":
            self.client = AsyncOpenAI(
                api_key=settings.OPENROUTER_API_KEY,
                base_url=settings.OPENROUTER_BASE_URL,
                default_headers={
                    "HTTP-Referer": "https://ai-tutor-system.com",
                    "X-Title": "AI Tutor System"
                }
            )
            print(f"AI : OpenRouter")
        else:
            self.client = AsyncOpenAI(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url=settings.DEEPSEEK_BASE_URL
            )
            print(f"AI : DeepSeek ")
    
    def get_model_name(self, model: str = None) -> str:
        """"""
        if model is None:
            model = settings.AI_MODEL
        
        #  OpenRouter  / deepseek/ 
        if self.provider == "openrouter" and "/" not in model:
            if model == "deepseek-chat":
                return "deepseek/deepseek-chat"
            elif model == "deepseek-reasoner":
                return "deepseek/deepseek-r1"
        
        #  DeepSeek  /
        if self.provider == "deepseek" and "/" in model:
            return model.split("/")[-1]
        
        return model
    
    async def _ensure_client(self):
        """确保 AI 客户端已初始化（每次调用前从数据库刷新配置）

        配置优先级：管理员前端设的非空值 > .env / settings 兜底
        表不存在或查询失败时，自动回退到 settings 的值
        """
        from app.core.database import database, system_settings_table

        # 默认用 settings 的值（.env 或 lifespan 覆盖后的值）
        if self.provider == "openrouter":
            api_key = settings.OPENROUTER_API_KEY
            base_url = settings.OPENROUTER_BASE_URL
            headers = {
                "HTTP-Referer": "https://ai-tutor-system.com",
                "X-Title": "AI Tutor System"
            }
        else:
            api_key = settings.DEEPSEEK_API_KEY
            base_url = settings.DEEPSEEK_BASE_URL
            headers = None

        # 尝试从数据库读取最新配置（管理员可能在前端修改过）
        # 表不存在或查询失败时，用 settings 的值兜底
        try:
            query = system_settings_table.select()
            rows = await database.fetch_all(query)
            db_settings = {row["setting_key"]: row["setting_value"] for row in rows}

            # 数据库的非空值优先覆盖（空值不覆盖，保留 settings 兜底）
            if self.provider == "openrouter":
                api_key = db_settings.get("OPENROUTER_API_KEY") or api_key
            else:
                api_key = db_settings.get("DEEPSEEK_API_KEY") or api_key
        except (sa.exc.SQLAlchemyError, KeyError) as e:
            logger.warning(f"从数据库读取系统配置失败，使用 settings 兜底: {e}")

        # 空值校验：提前抛带明确提示的 ValueError，避免传空 key 给 AsyncOpenAI
        if not api_key:
            key_name = "DEEPSEEK_API_KEY" if self.provider == "deepseek" else "OPENROUTER_API_KEY"
            logger.error(f"{key_name} 未配置")
            raise ValueError(
                "系统底层 AI 模型服务未配置或异常，请联系系统管理员处理。"
            )

        # 创建客户端
        if headers:
            self.client = AsyncOpenAI(
                api_key=api_key,
                base_url=base_url,
                default_headers=headers
            )
        else:
            self.client = AsyncOpenAI(
                api_key=api_key,
                base_url=base_url
            )

    async def call_deepseek_api(self, messages: List[Dict], model: str = None, stream: bool = False, temperature: float = 0.7, max_tokens: int = 2000) -> Any:
        """调用AI API - 统一入口"""
        await self._ensure_client()
        model = self.get_model_name(model)
        
        try:
            print(f"调用AI API: 模型={model} (提供商: {self.provider}), temperature={temperature}")
            print(f"消息数量: {len(messages)}")
            
            # 调用 AI API
            response = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                stream=stream,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            if stream:
                print("DeepSeek API")
                return response  # 
            else:
                print("DeepSeek API")
                
                # 
                try:
                    if hasattr(response, 'choices') and len(response.choices) > 0:
                        choice = response.choices[0]
                        if hasattr(choice, 'message'):
                            message_content = choice.message.content
                            message_role = getattr(choice.message, 'role', 'assistant')
                        else:
                            message_content = str(choice)
                            message_role = 'assistant'
                    else:
                        message_content = str(response)
                        message_role = 'assistant'
                    
                    # DeepSeek-R1
                    if message_content and '<think>' in message_content:
                        think_start = message_content.find('<think>')
                        think_end = message_content.find('</think>')
                        
                        if think_start != -1 and think_end != -1:
                            think_content = message_content[think_start + 7:think_end].strip()
                            final_answer = message_content[think_end + 8:].strip()
                            
                            formatted_content = ""
                            if think_content:
                                formatted_content += f"🤔 ****\n{think_content}\n\n"
                            if final_answer:
                                formatted_content += f" ****\n{final_answer}"
                            else:
                                formatted_content += f" ****\n{think_content}"
                            
                            message_content = formatted_content if formatted_content else message_content
                    
                    return {
                        "choices": [{
                            "message": {
                                "role": message_role,
                                "content": message_content
                            }
                        }],
                        "usage": {
                            "prompt_tokens": getattr(response.usage, 'prompt_tokens', 0) if hasattr(response, 'usage') and response.usage else 0,
                            "completion_tokens": getattr(response.usage, 'completion_tokens', 0) if hasattr(response, 'usage') and response.usage else 0,
                            "total_tokens": getattr(response.usage, 'total_tokens', 0) if hasattr(response, 'usage') and response.usage else 0
                        }
                    }
                except (AttributeError, IndexError, KeyError) as parse_error:
                    print(f" : {str(parse_error)}")
                    return await self._fallback_response(messages)
            
        except openai.APIError as e:
            print(f" DeepSeek API: {str(e)}")
            if stream:
                return self._fallback_stream(messages)
            else:
                return await self._fallback_response(messages)
    
    async def _fallback_stream(self, messages: List[Dict]):
        """"""
        response_dict = await self._fallback_response(messages)
        content = response_dict["choices"][0]["message"]["content"]
        
        #  OpenAI 
        class Delta:
            def __init__(self, content):
                self.content = content
        
        class Choice:
            def __init__(self, content):
                self.delta = Delta(content)
        
        class Chunk:
            def __init__(self, content):
                self.choices = [Choice(content)]
        
        # 
        chunk_size = 5
        for i in range(0, len(content), chunk_size):
            yield Chunk(content[i:i+chunk_size])
            await asyncio.sleep(0.05)
    
    async def _fallback_response(self, messages: List[Dict]) -> Dict:
        """API 调用失败时的备用响应"""
        user_message = messages[-1]['content'] if messages else ""

        # 根据用户消息内容返回相应的备用响应
        if "作业" in user_message or "题目" in user_message:
            response = f"关于'{user_message}'的回复：\n\n1. 请先尝试自己思考\n2. 参考教材相关章节\n3. 查看课堂笔记\n4. 与同学讨论\n5. 如有疑问请联系老师\n\n"
        elif "分析" in user_message:
            response = f"学习分析报告：\n\n- 基础知识掌握度：30%\n- 中等难度掌握度：50%\n- 高难度掌握度：20%\n\n建议加强基础知识的复习。\n"
        elif "教案" in user_message or "课程" in user_message:
            response = f"课程教案建议：\n\n1. 明确教学目标\n2. 设计互动环节\n3. 准备练习题\n4. 安排课后作业\n\n"
        else:
            response = f"AI 助教回复：关于'{user_message}'的问题，我暂时无法给出详细回答。\n\n- 请稍后重试\n- 检查网络连接\n- 联系管理员\n- 查看帮助文档\n\n"

        return {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": f"[系统提示] {response}"
                }
            }]
        }

    def analyze_difficulty_distribution(self, exercises):
        """分析难度分布"""
        difficulties = [ex.get('difficulty', 'medium') for ex in exercises]
        return {
            'easy': difficulties.count('easy'),
            'medium': difficulties.count('medium'),
            'hard': difficulties.count('hard')
        }

    def generate_weekly_schedule(self, weeks, hours_per_week):
        """生成每周学习计划"""
        schedule = []
        for week in range(1, weeks + 1):
            schedule.append({
                'week': week,
                'focus_area': f'第{week}周学习重点',
                'allocated_hours': hours_per_week,
                'learning_activities': [
                    '理论学习 (40%)',
                    '实践练习 (40%)',
                    '复习总结 (20%)'
                ]
            })
        return schedule

    def generate_milestones(self, weeks, target_skills):
        """生成学习里程碑"""
        milestones = []
        milestone_interval = max(2, weeks // 4)
        for i in range(0, weeks, milestone_interval):
            milestones.append({
                'week': i + milestone_interval,
                'milestone': f'掌握{target_skills[i % len(target_skills)] if target_skills else "核心技能"}',
                'success_criteria': ['完成相关练习', '通过测试']
            })
        return milestones

    def generate_learning_resources(self, target_skills, learning_style):
        """生成学习资源推荐"""
        resources = []
        for skill in target_skills:
            resources.append({
                'skill': skill,
                'resources': [
                    {'type': 'video', 'name': f'{skill}入门教程'},
                    {'type': 'exercise', 'name': f'{skill}练习题集'},
                    {'type': 'article', 'name': f'{skill}最佳实践'}
                ]
            })
        return resources

    def generate_assessment_plan(self, weeks):
        """生成评估计划"""
        return {
            'frequency': '每2周一次',
            'types': ['在线测试', '实践项目', '课堂参与'],
            'grading': {
                'tests': 40,
                'projects': 40,
                'participation': 20
            }
        }

    def calculate_success_probability(self, current_knowledge, available_time):
        """计算学习成功概率"""
        avg_knowledge = sum(current_knowledge.values()) / len(current_knowledge) if current_knowledge else 0
        time_factor = min(available_time / 10, 1.0)  # 10小时/周为满分
        return min(int(avg_knowledge * 0.6 + time_factor * 40), 95)

    def analyze_study_time(self, study_records, days):
        """分析学习时长"""
        total_minutes = sum(r.get('duration', 0) for r in study_records)
        return {
            'total_hours': round(total_minutes / 60, 1),
            'daily_average': round(total_minutes / days / 60, 1) if days > 0 else 0,
            'frequency': len(study_records)
        }

    def analyze_performance(self, exercise_results):
        """分析练习表现"""
        scores = [r.get('score', 0) for r in exercise_results if r.get('score') is not None]
        return {
            'average_score': round(sum(scores) / len(scores), 1) if scores else 0,
            'trend': '稳定',
            'best_areas': [],
            'improvement_areas': []
        }

    def analyze_knowledge_growth(self, study_records, exercise_results):
        """分析知识增长"""
        return {
            'knowledge_points_gained': 0,
            'skill_improvements': []
        }

    def analyze_learning_patterns(self, study_records):
        """分析学习模式"""
        return {
            'peak_hours': '待分析',
            'habits': '待分析'
        }

    def generate_personalized_recommendations(self, progress_analysis):
        """生成个性化推荐"""
        return ['继续保持当前学习节奏', '加强薄弱知识点练习']

    def generate_next_goals(self, progress_analysis):
        """生成下一阶段目标"""
        return ['完成当前课程学习', '提高练习正确率']

    def generate_motivation_tips(self, progress_analysis):
        """生成激励建议"""
        return ['坚持每天学习', '记录学习进步']

    def calculate_overall_progress(self, progress_analysis):
        """计算总体进度"""
        return 50  # 默认50%

    def generate_progress_chart_data(self, study_records):
        """生成进度图表数据"""
        return {'labels': [], 'data': []}

    def generate_performance_trend_data(self, exercise_results):
        """生成表现趋势数据"""
        return {'labels': [], 'data': []}

    def generate_knowledge_map_data(self, progress_analysis):
        """生成知识地图数据"""
        return {'nodes': [], 'edges': []}


# AI服务实例
ai_service = AIService()


async def stream_chat_response(messages: List[Dict], model: str, current_user: dict, chat_request: ChatRequest):
    """"""
    async def generate_stream():
        try:
            # API
            stream_response = await ai_service.call_deepseek_api(messages, model, stream=True)
            
            collected_content = ""
            conversation_id = chat_request.conversation_id or f"conv_{current_user['id']}_{int(datetime.now().timestamp())}"
            
            # 
            yield f"data: {json.dumps({'type': 'start', 'conversation_id': conversation_id}, ensure_ascii=False)}\n\n"
            
            # 
            async for chunk in stream_response:
                if chunk.choices and len(chunk.choices) > 0:
                    delta = chunk.choices[0].delta
                    if hasattr(delta, 'content') and delta.content:
                        content = delta.content
                        collected_content += content
                        
                        # 
                        yield f"data: {json.dumps({'type': 'content', 'content': content}, ensure_ascii=False)}\n\n"
                        
                        # 
                        await asyncio.sleep(0.01)
            
            # 
            final_content = collected_content
            if collected_content and '<think>' in collected_content:
                think_start = collected_content.find('<think>')
                think_end = collected_content.find('</think>')
                
                if think_start != -1 and think_end != -1:
                    think_content = collected_content[think_start + 7:think_end].strip()
                    final_answer = collected_content[think_end + 8:].strip()
                    
                    formatted_content = ""
                    if think_content:
                        formatted_content += f"🤔 ****\n{think_content}\n\n"
                    if final_answer:
                        formatted_content += f" ****\n{final_answer}"
                    else:
                        formatted_content += f" ****\n{think_content}"
                    
                    final_content = formatted_content
            
            # 
            user_message = None
            for msg in reversed(messages):
                if msg['role'] == 'user':
                    user_message = msg['content']
                    break
            
            if user_message:
                insert_query = ai_conversations_table.insert().values(
                    user_id=current_user['id'],
                    conversation_type='question_answer',
                    user_message=user_message,
                    ai_response=final_content,
                    context_data=chat_request.context or '',
                    created_at=datetime.now()
                )
                await database.execute(insert_query)
            
            # 
            yield f"data: {json.dumps({'type': 'end', 'final_content': final_content}, ensure_ascii=False)}\n\n"
            
        except (openai.APIError, KeyError, AttributeError, IndexError, sa.exc.SQLAlchemyError) as e:
            print(f" : {str(e)}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)}, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
        }
    )


@router.post("/chat", response_model=ChatResponse, summary="AI")
async def ai_chat(
    chat_request: ChatRequest,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI
    
    - **message**: 
    - **context**: 
    - **conversation_id**: ID
    """
    try:
        # 
        messages = []
        
        # 
        if chat_request.messages:
            # 
            messages = [{"role": msg.role, "content": msg.content} for msg in chat_request.messages]
            # 
            user_message = None
            for msg in reversed(chat_request.messages):
                if msg.role == 'user':
                    user_message = msg.content
                    break
            user_message = user_message or ""
        else:
            # 
            if not chat_request.message:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="请输入聊天消息"
                )
            
            # 
            if current_user['role'] == 'teacher':
                system_prompt = "AI"
            else:
                system_prompt = "AI"
            
            messages.append({"role": "system", "content": system_prompt})
            
            # 
            if chat_request.context:
                messages.append({"role": "system", "content": f"{chat_request.context}"})
            
            # 
            messages.append({"role": "user", "content": chat_request.message})
            user_message = chat_request.message
        
        # AI
        ai_response = None
        try:
            print(f" AI: {len(messages)}")
            # 
            selected_model = chat_request.model or settings.AI_MODEL
            print(f"🤖 : {selected_model}")
            
            # 
            if chat_request.stream:
                return await stream_chat_response(messages, selected_model, current_user, chat_request)
            
            ai_response = await ai_service.call_deepseek_api(messages, selected_model, stream=False)
            print(f" AI: {ai_response}")
            response_content = ai_response["choices"][0]["message"]["content"]
            print(f" AI: {response_content}")
        except (openai.APIError, KeyError, IndexError) as e:
            print(f" AI: {str(e)}")
            if ai_response:
                print(f" AI: {ai_response}")
            else:
                print(" AIAPI")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"AI: {str(e)}"
            )
        
        # ID
        conversation_id = chat_request.conversation_id or f"conv_{current_user['id']}_{int(datetime.now().timestamp())}"
        
        # 
        insert_query = ai_conversations_table.insert().values(
            user_id=current_user['id'],
            conversation_type='question_answer',
            user_message=user_message,
            ai_response=response_content,
            context_data=chat_request.context or '',
            created_at=datetime.now()
        )
        await database.execute(insert_query)
        
        return ChatResponse(
            response=response_content,
            conversation_id=conversation_id,
            timestamp=datetime.now()
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, KeyError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI: {str(e)}"
        )


@router.post("/lesson-plan", response_model=LessonPlanResponse, summary="")
async def generate_lesson_plan(
    plan_request: LessonPlanRequest,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI
    
    
    """
    try:
        # 
        if current_user['role'] != 'teacher':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="仅教师可执行此操作"
            )
        
        # 
        prompt = f"""
请为以下课程生成详细的教学计划：

课程主题：{plan_request.topic}
学科：{plan_request.subject}
年级：{plan_request.grade_level}
课时：{plan_request.duration}分钟
        """

        if plan_request.learning_objectives:
            prompt += f"\n学习目标：{', '.join(plan_request.learning_objectives)}"

        messages = [
            {"role": "system", "content": "你是一位经验丰富的教育专家，擅长制定详细的教学计划。请根据提供的信息生成结构化的教学计划，包括教学目标、教学内容、教学方法、课堂活动和评估方式。"},
            {"role": "user", "content": prompt}
        ]
        
        ai_response = await ai_service.call_deepseek_api(messages)
        
        # AI
        lesson_plan = LessonPlanResponse(
            title=f"{plan_request.subject} - {plan_request.topic}",
            objectives=plan_request.learning_objectives or [
                "",
                "", 
                ""
            ],
            content=ai_response["choices"][0]["message"]["content"],
            activities=[
                "",
                "",
                "",
                ""
            ],
            materials=[
                "PPT",
                "",
                "",
                ""
            ],
            assessment="(30%) + (40%) + (30%)"
        )
        
        # 
        print(f" {current_user['real_name']} {plan_request.topic}")
        
        return lesson_plan

    except HTTPException:
        raise
    except (openai.APIError, KeyError, IndexError, pydantic.ValidationError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成教学计划失败: {str(e)}"
        )


@router.get("/conversations", summary="")
async def get_conversation_history(
    conversation_id: Optional[str] = None,
    limit: int = 20,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI
    
    - **conversation_id**: ID
    - **limit**: 
    """
    try:
        query = ai_conversations_table.select().where(
            ai_conversations_table.c.user_id == current_user['id']
        )
        
        if conversation_id:
            query = query.where(ai_conversations_table.c.conversation_type == conversation_id)
        
        query = query.order_by(ai_conversations_table.c.created_at.desc()).limit(limit)
        
        conversations = await database.fetch_all(query)
        
        conversation_list = []
        for conv in conversations:
            conversation_list.append({
                "id": conv.id,
                "conversation_type": conv.conversation_type,
                "user_message": conv.user_message,
                "ai_response": conv.ai_response,
                "context_data": conv.context_data,
                "created_at": conv.created_at
            })
        
        return {
            "conversations": conversation_list,
            "total": len(conversation_list)
        }

    except (sa.exc.SQLAlchemyError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取对话历史失败: {str(e)}"
        )


@router.post("/analyze-homework", summary="AI")
async def analyze_homework(
    homework_content: str,
    assignment_id: Optional[int] = None,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI
    
    
    """
    try:
        if current_user['role'] != 'teacher':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="AI"
            )
        
        # 
        prompt = f"""
请分析以下学生作业内容，提供详细的分析报告：

1. 作业完成质量评估
2. 知识点掌握情况分析
3. 常见错误类型识别（按百分比统计）
4. 改进建议和学习方向

作业内容：
{homework_content}
        """

        messages = [
            {"role": "system", "content": "你是一位专业的教育分析师，擅长分析学生作业并提供有针对性的反馈。请用中文回答。"},
            {"role": "user", "content": prompt}
        ]
        
        ai_response = await ai_service.call_deepseek_api(messages)
        
        return {
            "analysis": ai_response["choices"][0]["message"]["content"],
            "suggestions": [
                "",
                "",
                ""
            ],
            "timestamp": datetime.now()
        }
        
    except HTTPException:
        raise
    except (openai.APIError, KeyError, IndexError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI: {str(e)}"
        )


@router.get("/suggestions/{student_id}", summary="")
async def get_learning_suggestions(
    student_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI
    
    
    """
    try:
        # 
        if current_user['role'] != 'teacher' and current_user['id'] != student_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问该学生的学习建议"
            )
        
        # 
        student_query = users_table.select().where(users_table.c.id == student_id)
        student = await database.fetch_one(student_query)
        
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="未找到该学生信息"
            )
        
        suggestions = {
            "personalized_plan": f"为{student['real_name']}量身定制的学习计划",
            "recommendations": [
                "每天安排固定时间复习课堂内容",
                "针对薄弱知识点进行专项练习",
                "多做历年真题和模拟试题",
                "积极参加课堂讨论和答疑"
            ],
            "resources": [
                "教材配套练习册",
                "在线学习平台课程",
                "Coursera等优质在线教育平台",
                "Kaggle等实践平台"
            ],
            "weekly_goals": [
                "每周完成2套模拟试卷",
                "每周阅读1篇学科相关文章",
                "每周整理1次错题本",
                "每周预习下周课程内容"
            ]
        }
        
        return suggestions

    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, KeyError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取学习建议失败: {str(e)}"
        )


@router.get("/", summary="AI")
async def get_ai_services():
    """AI"""
    return {
        "status": "",
        "version": "1.0.0",
        "features": [
            "/",
            "",
            "AI",
            "",
            ""
        ],
        "models": ["deepseek-chat"],
        "last_updated": datetime.now()
    }


@router.get("/models", summary="AI")
async def get_available_models(
    provider: Optional[str] = None,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI
    
    - **provider**:  (openrouter/deepseek)
    - AI
    """
    models = AVAILABLE_MODELS
    
    # 
    if provider:
        models = [m for m in models if m.get("provider") == provider]
    else:
        # 
        models = [m for m in models if m.get("provider") == settings.AI_PROVIDER]
    
    return {
        "models": models,
        "default_model": settings.AI_MODEL,
        "current_provider": settings.AI_PROVIDER,
        "total": len(models)
    }


@router.post("/grade-assignment", summary="AI")
async def grade_assignment(
    request: AssignmentGradingRequest,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI
    
    - **assignment_content**: 
    - **student_answer**: 
    - **subject**: 
    - **total_score**: 总分
    """
    try:
        messages = [
            {
                "role": "system",
                "content": f"""你是一位{request.subject}学科的批改专家，请根据以下标准评分：

1. 答案正确性（占60%）
2. 解题过程完整性（占20%）
3. 逻辑清晰度（占15%）
4. 书写规范性（占5%）

请给出分数和详细的评语，指出优点和需要改进的地方。"""
            },
            {
                "role": "user",
                "content": f"""作业题目：
{request.assignment_content}

学生答案：
{request.student_answer}

总分：{request.total_score}分

请评分并给出详细反馈。"""
            }
        ]
        
        response = await ai_service.call_deepseek_api(messages)
        ai_feedback = response["choices"][0]["message"]["content"]
        
        # 
        import re
        score_match = re.search(r'(\d+)\s*', ai_feedback)
        suggested_score = int(score_match.group(1)) if score_match else int(request.total_score * 0.75)
        
        return ResponseModel(
            success=True,
            message="",
            data={
                "score": suggested_score,
                "total_score": request.total_score,
                "feedback": ai_feedback,
                "graded_at": datetime.now().isoformat()
            }
        )
        
    except HTTPException:
        raise
    except (openai.APIError, KeyError, IndexError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI: {str(e)}"
        )


@router.post("/extract-knowledge", summary="")
async def extract_knowledge_points(
    request: KnowledgeExtractionRequest,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    - **content**: 
    - **subject**: 
    - **difficulty_level**:
    """
    try:
        messages = [
            {
                "role": "system",
                "content": f"""你是一位{request.subject}学科的教育专家，擅长从学习内容中提取关键知识点。

请按以下要求分析：
1. 提取核心知识点并分类
2. 标注每个知识点的难度等级
3. 说明知识点之间的关联关系
4. 指出重点和难点
5. 提供学习建议"""
            },
            {
                "role": "user",
                "content": f"""学科：{request.subject}
难度等级：{request.difficulty_level}

请分析以下学习内容，提取知识点：

{request.content}

请以结构化的格式输出分析结果。"""
            }
        ]
        
        response = await ai_service.call_deepseek_api(messages)
        knowledge_analysis = response["choices"][0]["message"]["content"]
        
        return ResponseModel(
            success=True,
            message="",
            data={
                "analysis": knowledge_analysis,
                "subject": request.subject,
                "difficulty_level": request.difficulty_level,
                "extracted_at": datetime.now().isoformat()
            }
        )

    except (openai.APIError, KeyError, IndexError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"提取知识点失败: {str(e)}"
        )


@router.post("/generate-study-plan", summary="")
async def generate_study_plan(
    request: StudyPlanRequest,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    - **student_level**: 学生当前水平
    - **target_goals**: 学习目标列表
    - **subject**: 学科
    - **duration_weeks**: 计划周数
    """
    try:
        goals_text = "\n".join([f"- {goal}" for goal in request.target_goals])

        messages = [
            {
                "role": "system",
                "content": f"""你是一位{request.subject}学科的学习规划专家，请根据学生情况制定个性化的学习计划。

请确保计划包含：
1. 每周具体的学习内容安排
2. 合理的时间分配建议
3. 学习方法和技巧指导
4. 阶段性检验和复习节点
5. 推荐的学习资源"""
            },
            {
                "role": "user",
                "content": f"""学生信息：
- 当前水平：{request.student_level}
- 学科：{request.subject}
- 计划周期：{request.duration_weeks}周

学习目标：
{goals_text}

"""
            }
        ]
        
        response = await ai_service.call_deepseek_api(messages)
        study_plan = response["choices"][0]["message"]["content"]
        
        return ResponseModel(
            success=True,
            message="",
            data={
                "plan": study_plan,
                "student_level": request.student_level,
                "subject": request.subject,
                "duration_weeks": request.duration_weeks,
                "goals": request.target_goals,
                "created_at": datetime.now().isoformat()
            }
        )

    except (openai.APIError, KeyError, IndexError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成学习计划失败: {str(e)}"
        )


@router.post("/generate-questions", summary="")
async def generate_questions(
    request: QuestionGenerationRequest,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    - **topic**: 
    - **question_type**: 
    - **difficulty**: 
    - **count**:
    """
    try:
        messages = [
            {
                "role": "system",
                "content": f"""你是一位专业的出题专家，擅长根据教学需求生成高质量的练习题。

请遵循以下原则：
1. 题目内容准确、表述清晰
2. 难度符合指定要求
3. 覆盖主要知识点
4. 选项设计合理（选择题干扰项要有迷惑性但不能有争议）
5. 提供标准答案和解析"""
            },
            {
                "role": "user",
                "content": f"""请生成{request.count}道关于"{request.topic}"的{request.question_type}，难度为{request.difficulty}。

请按以下格式输出：
1. 题目内容
[选项A]（如适用）
[选项B]（如适用）
[选项C]（如适用）
[选项D]（如适用）

2. ...

每道题请附带标准答案和简要解析。"""
            }
        ]
        
        response = await ai_service.call_deepseek_api(messages)
        questions = response["choices"][0]["message"]["content"]
        
        return ResponseModel(
            success=True,
            message="",
            data={
                "questions": questions,
                "topic": request.topic,
                "question_type": request.question_type,
                "difficulty": request.difficulty,
                "count": request.count,
                "generated_at": datetime.now().isoformat()
            }
        )

    except (openai.APIError, KeyError, IndexError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成题目失败: {str(e)}"
        )


@router.post("/recommend-exercises", summary="")
async def recommend_exercises(
    student_level: str,
    weak_areas: List[str],
    learning_goals: List[str],
    subject: str = "AI",
    difficulty_preference: str = "adaptive",
    exercise_count: int = 10,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    - **student_level**: 
    - **weak_areas**: 
    - **learning_goals**: 
    - **subject**: 
    - **difficulty_preference**: adaptive/easy/medium/hard
    - **exercise_count**:
    """
    try:
        #
        weak_areas_text = "\n".join([f"- {area}" for area in weak_areas])
        goals_text = "\n".join([f"- {goal}" for goal in learning_goals])
        
        messages = [
            {
                "role": "system",
                "content": f"""{subject}


{student_level}

{weak_areas_text}


{goals_text}

{difficulty_preference}


1. 
2. 
3. 
4. 
5. 
6. """
            },
            {
                "role": "user",
                "content": f"{exercise_count}{subject}JSONtitle, knowledge_points, difficulty, estimated_time, description, hints"
            }
        ]
        
        response = await ai_service.call_deepseek_api(messages)
        ai_recommendation = response["choices"][0]["message"]["content"]
        
        # JSON
        exercises = []
        try:
            import re
            # JSON
            json_match = re.search(r'\[.*\]', ai_recommendation, re.DOTALL)
            if json_match:
                import json
                exercises = json.loads(json_match.group())
        except (json.JSONDecodeError, ValueError):
            # JSON 解析失败，使用兜底练习题
            exercises = [
                {
                    "title": f" {i+1}",
                    "knowledge_points": weak_areas[:3] if weak_areas else [""],
                    "difficulty": difficulty_preference if difficulty_preference != "adaptive" else "medium",
                    "estimated_time": "30",
                    "description": f"{weak_areas[i % len(weak_areas)] if weak_areas else ''}",
                    "hints": ["", ""]
                }
                for i in range(min(exercise_count, 5))
            ]
        
        # 
        recommendation_record = {
            "user_id": current_user['id'],
            "recommendation_type": "exercise",
            "student_level": student_level,
            "weak_areas": weak_areas,
            "learning_goals": learning_goals,
            "recommendations": exercises,
            "ai_response": ai_recommendation
        }
        
        # 
        
        return ResponseModel(
            success=True,
            message="",
            data={
                "exercises": exercises,
                "student_profile": {
                    "level": student_level,
                    "weak_areas": weak_areas,
                    "goals": learning_goals
                },
                "recommendation_summary": {
                    "total_exercises": len(exercises),
                    "difficulty_distribution": ai_service.analyze_difficulty_distribution(exercises),
                    "knowledge_coverage": list(set(weak_areas + [point for ex in exercises for point in ex.get('knowledge_points', [])]))
                },
                "recommendation_record": recommendation_record,
                "generated_at": datetime.now().isoformat()
            }
        )

    except (openai.APIError, KeyError, IndexError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"推荐练习题失败: {str(e)}"
        )


@router.post("/adaptive-learning-path", summary="")
async def generate_adaptive_learning_path(
    current_knowledge: Dict[str, int],  # : (0-100)
    target_skills: List[str],
    available_time_per_week: int,  # ()
    learning_style: str = "balanced",  # : visual/auditory/kinesthetic/balanced
    timeline_weeks: int = 8,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    - **current_knowledge**: 
    - **target_skills**: 
    - **available_time_per_week**: 
    - **learning_style**: 
    - **timeline_weeks**:
    """
    try:
        #
        knowledge_analysis = {
            "strong_areas": [k for k, v in current_knowledge.items() if v >= 80],
            "developing_areas": [k for k, v in current_knowledge.items() if 50 <= v < 80],
            "weak_areas": [k for k, v in current_knowledge.items() if v < 50]
        }
        
        knowledge_text = f"""
知识掌握情况：
- 掌握良好：{', '.join(knowledge_analysis['strong_areas']) or '无'}
- 正在提升：{', '.join(knowledge_analysis['developing_areas']) or '无'}
- 需要加强：{', '.join(knowledge_analysis['weak_areas']) or '无'}

目标技能：{', '.join(target_skills)}
学习风格：{learning_style}
每周可用时间：{available_time_per_week}小时
计划周期：{timeline_weeks}周
        """

        messages = [
            {
                "role": "system",
                "content": """你是一位AI学习路径规划专家，请根据学生的知识掌握情况和学习目标，制定个性化的自适应学习路径。

学习路径应包含：
1. 学习阶段划分和时间安排
2. 每个阶段的具体学习内容
3. 难度递进的练习安排
4. 阶段性评估节点
5. 灵活调整建议"""
            },
            {
                "role": "user",
                "content": f"\n{knowledge_text}"
            }
        ]
        
        response = await ai_service.call_deepseek_api(messages)
        learning_path = response["choices"][0]["message"]["content"]
        
        # 
        learning_plan = {
            "overview": {
                "total_weeks": timeline_weeks,
                "weekly_hours": available_time_per_week,
                "learning_style": learning_style,
                "focus_areas": knowledge_analysis['weak_areas'] + target_skills
            },
            "weekly_schedule": ai_service.generate_weekly_schedule(timeline_weeks, available_time_per_week),
            "milestones": ai_service.generate_milestones(timeline_weeks, target_skills),
            "resources": ai_service.generate_learning_resources(target_skills, learning_style),
            "assessment_plan": ai_service.generate_assessment_plan(timeline_weeks)
        }
        
        return ResponseModel(
            success=True,
            message="",
            data={
                "learning_path": learning_path,
                "structured_plan": learning_plan,
                "personalization": {
                    "knowledge_analysis": knowledge_analysis,
                    "recommended_focus": knowledge_analysis['weak_areas'][:3],
                    "estimated_completion": f"{timeline_weeks}",
                    "success_probability": ai_service.calculate_success_probability(current_knowledge, available_time_per_week)
                },
                "created_at": datetime.now().isoformat()
            }
        )

    except (openai.APIError, KeyError, IndexError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成自适应学习路径失败: {str(e)}"
        )


@router.post("/analyze-learning-progress", summary="")
async def analyze_learning_progress(
    study_records: List[Dict],  # 
    exercise_results: List[Dict],  # 
    time_period_days: int = 30,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    - **study_records**: 
    - **exercise_results**: 
    - **time_period_days**:
    """
    try:
        #
        progress_analysis = {
            "study_time_analysis": ai_service.analyze_study_time(study_records, time_period_days),
            "performance_analysis": ai_service.analyze_performance(exercise_results),
            "knowledge_growth": ai_service.analyze_knowledge_growth(study_records, exercise_results),
            "learning_patterns": ai_service.analyze_learning_patterns(study_records)
        }
        
        analysis_summary = f"""
分析周期：{time_period_days}天

1. 学习时间分析
   - 总学习时长：{progress_analysis['study_time_analysis']['total_hours']}小时
   - 日均学习时长：{progress_analysis['study_time_analysis']['daily_average']}小时
   - 学习频率：{progress_analysis['study_time_analysis']['frequency']}

2. 表现分析
   - 平均分数：{progress_analysis['performance_analysis']['average_score']}
   - 成绩趋势：{progress_analysis['performance_analysis']['trend']}
   - 优势领域：{progress_analysis['performance_analysis']['best_areas']}
   - 待提升领域：{progress_analysis['performance_analysis']['improvement_areas']}

3. 知识增长
   - 新增知识点：{progress_analysis['knowledge_growth']['knowledge_points_gained']}
   - 技能提升：{progress_analysis['knowledge_growth']['skill_improvements']}

4. 学习模式
   - 高效学习时段：{progress_analysis['learning_patterns']['peak_hours']}
   - 学习习惯：{progress_analysis['learning_patterns']['habits']}
        """

        messages = [
            {
                "role": "system",
                "content": """你是一位专业的学习分析师，请根据学生的学习数据提供深入的分析报告。

请从以下维度进行分析：
1. 学习投入度评估
2. 学习效果分析
3. 进步趋势判断
4. 潜在问题识别
5. 针对性改进建议"""
            },
            {
                "role": "user",
                "content": f"请分析以下学习数据并给出专业建议：\n{analysis_summary}"
            }
        ]
        
        response = await ai_service.call_deepseek_api(messages)
        ai_analysis = response["choices"][0]["message"]["content"]
        
        # 
        learning_report = {
            "summary": progress_analysis,
            "ai_insights": ai_analysis,
            "recommendations": ai_service.generate_personalized_recommendations(progress_analysis),
            "goals_for_next_period": ai_service.generate_next_goals(progress_analysis),
            "motivation_tips": ai_service.generate_motivation_tips(progress_analysis)
        }
        
        return ResponseModel(
            success=True,
            message="",
            data={
                "analysis_period": f"{time_period_days}",
                "overall_progress": ai_service.calculate_overall_progress(progress_analysis),
                "detailed_report": learning_report,
                "visual_data": {
                    "progress_chart": ai_service.generate_progress_chart_data(study_records),
                    "performance_trend": ai_service.generate_performance_trend_data(exercise_results),
                    "knowledge_map": ai_service.generate_knowledge_map_data(progress_analysis)
                },
                "generated_at": datetime.now().isoformat()
            }
        )

    except (openai.APIError, KeyError, IndexError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"分析学习进度失败: {str(e)}"
        )

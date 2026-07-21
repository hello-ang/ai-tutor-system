#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 在线编程API
支持Python、JavaScript、Java、C++等多种编程语言的在线运行
包含AI代码分析和智能辅导功能
"""

import asyncio
import json
import subprocess
import tempfile
import os
import time
import sys
import logging
import sqlalchemy as sa
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)

# resource模块仅在Unix/Linux系统上可用
try:
    import resource
    HAS_RESOURCE = True
except ImportError:
    HAS_RESOURCE = False
    resource = None
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ValidationError

from ..core.database import (
    database, coding_exercises_table, code_submissions_table,
    code_drafts_table, users_table
)
from ..core.config import settings
from ..models.schemas import (
    CodingExerciseCreate, CodingExerciseUpdate, CodingExerciseResponse,
    CodeSubmissionCreate, CodeSubmissionResponse, CodeExecutionRequest,
    CodeExecutionResponse, CodeDraftCreate, CodeDraftUpdate, CodeDraftResponse,
    AICodeReviewRequest, AICodeReviewResponse, ResponseModel
)
from ..utils.security import get_current_user_id
from .ai_service import ai_service

router = APIRouter(tags=["在线编程"])


# ========== 代码执行器 ==========

class CodeExecutor:
    """多语言代码执行器 - 支持安全沙箱执行"""

    # 各语言执行配置
    LANGUAGE_CONFIG = {
        "python": {
            "extension": ".py",
            "command": ["python"],
            "timeout": 10,
            "memory_limit": 128 * 1024 * 1024,  # 128MB
        },
        "javascript": {
            "extension": ".js",
            "command": ["node"],
            "timeout": 10,
            "memory_limit": 128 * 1024 * 1024,
        },
        "java": {
            "extension": ".java",
            "command": ["javac"],  # 编译命令
            "run_command": ["java"],  # 运行命令
            "timeout": 15,
            "memory_limit": 256 * 1024 * 1024,
        },
        "cpp": {
            "extension": ".cpp",
            "command": ["g++"],  # 编译命令
            "run_command": None,  # 运行时动态确定（Windows用.exe，Linux用可执行文件）
            "timeout": 10,
            "memory_limit": 128 * 1024 * 1024,
        },
        "c": {
            "extension": ".c",
            "command": ["gcc"],
            "run_command": None,
            "timeout": 10,
            "memory_limit": 128 * 1024 * 1024,
        },
    }

    @staticmethod
    def _get_safe_env() -> dict:
        """获取清理后的环境变量，防止用户代码读取密钥（SECRET_KEY、API_KEY 等）"""
        return {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONPATH": os.environ.get("PYTHONPATH", ""),
            "JAVA_HOME": os.environ.get("JAVA_HOME", ""),
            "LANG": os.environ.get("LANG", "en_US.UTF-8"),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),  # Windows 必需
        }

    @staticmethod
    def set_resource_limits(memory_limit: int):
        """设置Unix/Linux系统资源限制（内存/CPU）"""
        def limit_resources():
            if HAS_RESOURCE:
                try:
                    # 内存限制
                    resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
                    # CPU时间限制
                    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
                except (OSError, ValueError) as e:
                    logger.warning(f"设置资源限制失败: {e}")
        return limit_resources

    @staticmethod
    def _sync_run_code(executable: str, args: List[str], input_data: Optional[str], timeout: int, cwd: Optional[str] = None) -> Dict:
        """同步执行代码（为Windows兼容，不使用asyncio子进程）"""
        start_time = time.time()
        cmd = [executable] + args if args else [executable]
        # 清理环境变量，防止用户代码读取密钥（SECRET_KEY、API_KEY 等）
        safe_env = CodeExecutor._get_safe_env()
        # Linux 下设置资源限制（内存/CPU），防止学生代码耗尽宿主机资源
        if HAS_RESOURCE:
            preexec_fn = CodeExecutor.set_resource_limits(128 * 1024 * 1024)
        else:
            preexec_fn = None
        try:
            result = subprocess.run(
                cmd,
                input=input_data,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=cwd,
                env=safe_env,
                preexec_fn=preexec_fn  # type: ignore[arg-type]
            )
            execution_time = (time.time() - start_time) * 1000

            if result.returncode == 0:
                return {
                    "success": True,
                    "output": result.stdout.strip(),
                    "error": None,
                    "execution_time": round(execution_time, 3),
                    "status": "success"
                }
            else:
                return {
                    "success": False,
                    "output": result.stdout.strip() if result.stdout else None,
                    "error": result.stderr.strip() or f"程序退出，返回码: {result.returncode}",
                    "execution_time": round(execution_time, 3),
                    "status": "error"
                }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "output": None,
                "error": f"执行超时（{timeout}秒）",
                "execution_time": timeout * 1000,
                "status": "timeout"
            }
        except FileNotFoundError as e:
            return {
                "success": False,
                "output": None,
                "error": f"找不到编译器/解释器: {executable}，请确认已安装并添加到PATH",
                "execution_time": 0,
                "status": "error"
            }

    @classmethod
    async def execute_python(cls, code: str, input_data: Optional[str] = None, timeout: int = 10) -> Dict:
        """执行Python代码 - 异步+Windows兼容"""
        temp_file = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
                f.write(code)
                temp_file = f.name

            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                cls._sync_run_code,
                sys.executable, [temp_file], input_data, timeout, None
            )
            return result

        except (OSError, subprocess.SubprocessError, RuntimeError) as e:
            import traceback
            err_msg = f"{type(e).__name__}: {str(e)}"
            logger.error(f"执行Python代码失败: {err_msg}\n{traceback.format_exc()}")
            return {
                "success": False,
                "output": None,
                "error": f"执行失败: {err_msg}",
                "execution_time": 0,
                "status": "error"
            }
        finally:
            if temp_file and os.path.exists(temp_file):
                try: os.unlink(temp_file)
                except OSError: pass

    @classmethod
    async def execute_javascript(cls, code: str, input_data: Optional[str] = None, timeout: int = 10) -> Dict:
        """执行JavaScript代码 - 异步+Windows兼容"""
        temp_file = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.js', delete=False, encoding='utf-8') as f:
                f.write(code)
                temp_file = f.name

            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                cls._sync_run_code,
                'node', [temp_file], input_data, timeout, None
            )
            return result

        except (OSError, subprocess.SubprocessError, RuntimeError) as e:
            import traceback
            err_msg = f"{type(e).__name__}: {str(e)}"
            logger.error(f"执行JS代码失败: {err_msg}\n{traceback.format_exc()}")
            return {
                "success": False,
                "output": None,
                "error": f"JS执行失败: {err_msg}",
                "execution_time": 0,
                "status": "error"
            }
        finally:
            if temp_file and os.path.exists(temp_file):
                try: os.unlink(temp_file)
                except OSError: pass

    @classmethod
    async def execute_java(cls, code: str, input_data: Optional[str] = None, timeout: int = 15) -> Dict:
        """执行Java代码 - 需要编译+运行，Windows兼容"""
        import shutil
        temp_dir = tempfile.mkdtemp()
        try:
            file_path = os.path.join(temp_dir, "Main.java")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code)

            def _run_java():
                start_time = time.time()
                safe_env = CodeExecutor._get_safe_env()
                # 1. 编译
                compile_result = subprocess.run(
                    ['javac', '-encoding', 'UTF-8', 'Main.java'],
                    cwd=temp_dir, capture_output=True, text=True, timeout=30,
                    env=safe_env
                )
                if compile_result.returncode != 0:
                    return {
                        "success": False, "output": None,
                        "error": "编译错误: " + compile_result.stderr.strip(),
                        "execution_time": 0, "status": "error"
                    }
                # 2. 运行
                run_result = subprocess.run(
                    ['java', '-Dfile.encoding=UTF-8', 'Main'], cwd=temp_dir,
                    input=input_data, capture_output=True, text=True, timeout=timeout,
                    env=safe_env
                )
                execution_time = (time.time() - start_time) * 1000
                if run_result.returncode == 0:
                    return {"success": True, "output": run_result.stdout.strip(), "error": None,
                            "execution_time": round(execution_time, 3), "status": "success"}
                else:
                    return {"success": False, "output": None,
                            "error": run_result.stderr.strip() or f"运行错误，返回码: {run_result.returncode}",
                            "execution_time": round(execution_time, 3), "status": "error"}

            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, _run_java)

        except subprocess.TimeoutExpired:
            return {"success": False, "output": None, "error": f"执行超时（{timeout}s）", "execution_time": timeout * 1000, "status": "timeout"}
        except (OSError, subprocess.SubprocessError) as e:
            import traceback
            err_msg = f"{type(e).__name__}: {str(e)}"
            logger.error(f"执行Java代码失败: {err_msg}\n{traceback.format_exc()}")
            return {"success": False, "output": None, "error": f"Java执行错误: {err_msg}", "execution_time": 0, "status": "error"}
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    @classmethod
    async def execute_cpp(cls, code: str, language: str = "cpp", input_data: Optional[str] = None, timeout: int = 10) -> Dict:
        """执行C/C++代码 - 需要编译+运行，Windows/Linux跨平台兼容"""
        import shutil
        temp_dir = tempfile.mkdtemp()
        is_windows = sys.platform == 'win32'
        try:
            ext = ".cpp" if language == "cpp" else ".c"
            compiler = "g++" if language == "cpp" else "gcc"
            source_name = f"program{ext}"
            exe_name = "program.exe" if is_windows else "program"
            source_path = os.path.join(temp_dir, source_name)
            exe_path = os.path.join(temp_dir, exe_name)

            with open(source_path, "w", encoding="utf-8") as f:
                f.write(code)

            def _run_cpp():
                start_time = time.time()
                safe_env = CodeExecutor._get_safe_env()
                # 1. 编译
                compile_cmd = [compiler, source_name, '-o', exe_name]
                if is_windows:
                    compile_cmd.append('-lstdc++')
                compile_result = subprocess.run(
                    compile_cmd,
                    cwd=temp_dir, capture_output=True, text=True, timeout=30,
                    env=safe_env
                )
                if compile_result.returncode != 0:
                    return {
                        "success": False, "output": None,
                        "error": "编译错误: " + compile_result.stderr.strip(),
                        "execution_time": 0, "status": "error"
                    }
                # 2. 运行
                run_cmd = [exe_path if is_windows else f'./{exe_name}']
                run_result = subprocess.run(
                    run_cmd, cwd=temp_dir,
                    input=input_data, capture_output=True, text=True, timeout=timeout,
                    env=safe_env
                )
                execution_time = (time.time() - start_time) * 1000
                if run_result.returncode == 0:
                    return {"success": True, "output": run_result.stdout.strip(), "error": None,
                            "execution_time": round(execution_time, 3), "status": "success"}
                else:
                    return {"success": False, "output": None,
                            "error": run_result.stderr.strip() or f"运行错误，返回码: {run_result.returncode}",
                            "execution_time": round(execution_time, 3), "status": "error"}

            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, _run_cpp)

        except subprocess.TimeoutExpired:
            return {"success": False, "output": None, "error": f"执行超时（{timeout}s）", "execution_time": timeout * 1000, "status": "timeout"}
        except (OSError, subprocess.SubprocessError) as e:
            import traceback
            lang_name = "C++" if language == "cpp" else "C"
            err_msg = f"{type(e).__name__}: {str(e)}"
            logger.error(f"执行{lang_name}代码失败: {err_msg}\n{traceback.format_exc()}")
            return {"success": False, "output": None, "error": f"{lang_name}执行错误: {err_msg}", "execution_time": 0, "status": "error"}
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    @staticmethod
    async def _kill_process(process):
        """终止进程（跨平台）"""
        try:
            if sys.platform == 'win32':
                # Windows 使用taskkill强制终止进程树
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(process.pid)], capture_output=True)
            else:
                process.kill()
            await process.wait()
        except (OSError, subprocess.SubprocessError):
            pass

    @classmethod
    async def execute_code(cls, language: str, code: str, input_data: Optional[str] = None, timeout: int = 10) -> Dict:
        """统一代码执行入口"""
        language = language.lower()
        if language == "python":
            return await cls.execute_python(code, input_data, timeout)
        elif language in ("javascript", "js"):
            return await cls.execute_javascript(code, input_data, timeout)
        elif language == "java":
            return await cls.execute_java(code, input_data, timeout)
        elif language == "cpp":
            return await cls.execute_cpp(code, "cpp", input_data, timeout)
        elif language == "c":
            return await cls.execute_cpp(code, "c", input_data, timeout)
        else:
            return {
                "success": False,
                "output": None,
                "error": f"不支持的编程语言: {language}，目前支持Python、JavaScript、Java、C、C++",
                "execution_time": 0,
                "status": "error"
            }


# ========== AI代码评审模块 ==========

class AICodeReviewer:
    """AI代码评审器 - 分析代码质量、给出优化建议"""

    @staticmethod
    async def review_code(code: str, language: str, exercise_description: Optional[str] = None) -> Dict:
        """调用AI进行代码评审"""
        try:
            system_prompt = f"""你是一位资深的{language}编程专家，请对用户提交的代码进行专业评审。评审要求：
1. 给出0-100的综合评分
2. 评价代码整体质量（优秀/良好/一般/较差）
3. 指出代码中的错误和潜在bug
4. 提出代码风格改进建议
5. 给出性能优化建议
6. 分析算法复杂度
7. 检查是否符合编程最佳实践

请严格按照以下JSON格式返回结果（不要有其他多余文字）：
{{
    "overall_score": 评分(0-100),
    "code_quality": "优秀/良好/一般/较差",
    "suggestions": [
        {{"type": "error/warning/improvement", "line": 行号(数字), "message": "问题描述", "solution": "修复建议"}}
    ],
    "optimizations": [
        {{"description": "优化点描述", "current_code": "原有代码片段", "optimized_code": "优化后代码", "benefits": "优化收益"}}
    ],
    "algorithm_analysis": {{
        "time_complexity": "时间复杂度",
        "space_complexity": "空间复杂度",
        "efficiency_rating": "效率评价"
    }},
    "best_practices": ["最佳实践点1", "最佳实践点2"],
    "security_issues": [
        {{"severity": "high/medium/low", "issue": "安全问题描述", "recommendation": "修复建议"}}
    ],
    "performance_tips": ["性能建议1", "性能建议2"]
}}"""

            user_prompt = f"请评审以下{language}代码：\n\n```{language}\n{code}\n```"
            if exercise_description:
                user_prompt += f"\n\n题目要求：{exercise_description}"

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]

            # 使用统一的AI调用接口
            response = await ai_service.call_deepseek_api(messages, temperature=0.3)
            ai_content = response["choices"][0]["message"]["content"]

            # 尝试解析JSON结果
            try:
                import re
                json_match = re.search(r'(\{.*\})', ai_content, re.DOTALL)
                if json_match:
                    try:
                        review_result = json.loads(json_match.group(1))
                    except json.JSONDecodeError:
                        # 尝试清理Markdown代码块标记
                        cleaned_json = json_match.group(1).replace('```json', '').replace('```', '').strip()
                        review_result = json.loads(cleaned_json)
                else:
                    review_result = AICodeReviewer._parse_text_response(ai_content)
            except (json.JSONDecodeError, TypeError, AttributeError) as e:
                logger.warning(f"解析AI评审JSON结果失败: {e}")
                review_result = AICodeReviewer._parse_text_response(ai_content)

            return review_result

        except (KeyError, IndexError, TypeError, ValueError, OSError) as e:
            import traceback
            logger.error(f"AI代码评审失败: {str(e)}\n{traceback.format_exc()}")
            return AICodeReviewer._get_default_review()

    @staticmethod
    def _parse_text_response(content: str) -> Dict:
        """当AI返回非JSON格式时的文本解析 fallback"""
        return {
            "overall_score": 75,
            "code_quality": "一般",
            "suggestions": [{"type": "info", "line": 0, "message": content[:500], "solution": ""}],
            "optimizations": [],
            "algorithm_analysis": {
                "time_complexity": "未分析",
                "space_complexity": "未分析",
                "efficiency_rating": "未评价"
            },
            "best_practices": ["建议编写更详细的注释"],
            "security_issues": [],
            "performance_tips": []
        }

    @staticmethod
    def _get_default_review() -> Dict:
        """默认评审结果（AI服务不可用时返回）"""
        return {
            "overall_score": 70,
            "code_quality": "一般",
            "suggestions": [{"type": "info", "line": 0, "message": "AI评审服务暂时不可用，请稍后再试", "solution": ""}],
            "optimizations": [],
            "algorithm_analysis": {
                "time_complexity": "未分析",
                "space_complexity": "未分析",
                "efficiency_rating": "未评价"
            },
            "best_practices": [],
            "security_issues": [],
            "performance_tips": []
        }


# ========== 代码执行相关API ==========

@router.post("/execute", response_model=CodeExecutionResponse, summary="执行代码")
async def execute_code(
    request: CodeExecutionRequest,
    current_user_id: int = Depends(get_current_user_id)
):
    """
    在线执行代码接口

    - 支持Python、JavaScript、Java、C、C++
    - 自动超时控制
    - 资源使用限制
    - 执行结果实时返回

    注意：沙箱未做完整隔离（无 chroot/seccomp/namespace），默认通过
    CODING_EXECUTION_ENABLED 开关关闭。运维确认风险并完成加固后可在 .env 启用。
    """
    if not settings.CODING_EXECUTION_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="代码执行功能暂未开放（沙箱未完成隔离加固）。请联系管理员。"
        )
    try:
        # 执行代码
        result = await CodeExecutor.execute_code(
            language=request.language,
            code=request.code,
            input_data=request.input_data,
            timeout=request.timeout
        )

        return CodeExecutionResponse(**result)

    except (TypeError, ValueError, ValidationError) as e:
        import traceback
        logger.error(f"代码执行接口异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"代码执行失败: {str(e)}"
        )


@router.post("/ai-review", summary="AI代码评审")
async def ai_code_review(
    request: AICodeReviewRequest,
    current_user_id: int = Depends(get_current_user_id)
):
    """
    AI智能代码评审接口
    
    - 代码质量评分
    - 错误检测与修复建议
    - 性能优化建议
    - 算法复杂度分析
    - 安全漏洞检查
    """
    try:
        review_result = await AICodeReviewer.review_code(
            code=request.code,
            language=request.language,
            exercise_description=request.exercise_description
        )

        return ResponseModel(
            success=True,
            message="评审完成",
            data=review_result
        )

    except (KeyError, TypeError, ValueError, RuntimeError) as e:
        import traceback
        logger.error(f"AI评审接口异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI评审失败: {str(e)}"
        )


@router.post("/execute-and-review", summary="执行代码并AI评审")
async def execute_and_review(
    request: CodeExecutionRequest,
    exercise_id: Optional[int] = None,
    current_user_id: int = Depends(get_current_user_id)
):
    """
    同时执行代码并进行AI评审（并行执行提升速度）

    注意：受 CODING_EXECUTION_ENABLED 开关控制，与 /execute 一致。
    """
    if not settings.CODING_EXECUTION_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="代码执行功能暂未开放（沙箱未完成隔离加固）。请联系管理员。"
        )
    try:
        # 并行执行代码运行和AI评审
        execution_task = CodeExecutor.execute_code(
            language=request.language,
            code=request.code,
            input_data=request.input_data,
            timeout=request.timeout
        )

        review_task = AICodeReviewer.review_code(
            code=request.code,
            language=request.language
        )

        execution_result, review_result = await asyncio.gather(execution_task, review_task)

        # 保存提交记录
        submission_data = {
            "user_id": current_user_id,
            "exercise_id": exercise_id,
            "code_content": request.code,
            "programming_language": request.language,
            "execution_result": execution_result.get("output"),
            "execution_time": execution_result.get("execution_time"),
            "status": execution_result.get("status"),
            "error_message": execution_result.get("error"),
            "ai_suggestions": json.dumps(review_result, ensure_ascii=False),
            "ai_score": review_result.get("overall_score"),
            "submitted_at": datetime.now()
        }

        query = code_submissions_table.insert().values(**submission_data)
        submission_id = await database.execute(query)

        return ResponseModel(
            success=True,
            message="执行并评审完成",
            data={
                "execution": execution_result,
                "review": review_result,
                "submission_id": submission_id
            }
        )

    except (TypeError, ValueError, sa.exc.OperationalError, sa.exc.IntegrityError, RuntimeError) as e:
        import traceback
        logger.error(f"执行并评审接口异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"执行失败: {str(e)}"
        )


# ========== 编程题目相关API ==========

@router.get("/exercises", summary="获取编程题目列表")
async def get_exercises(
    language: Optional[str] = None,
    difficulty: Optional[str] = None,
    page: int = 1,
    page_size: int = 10,
    current_user_id: int = Depends(get_current_user_id)
):
    """分页获取编程练习题目列表"""
    try:
        query = coding_exercises_table.select().where(coding_exercises_table.c.is_active == True)

        if language:
            query = query.where(coding_exercises_table.c.programming_language == language)
        if difficulty:
            query = query.where(coding_exercises_table.c.difficulty_level == difficulty)

        # 统计总数
        from sqlalchemy import func, select
        count_query = select(func.count()).select_from(query.alias())
        total = await database.fetch_val(count_query)

        # 分页查询
        query = query.order_by(coding_exercises_table.c.id.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        exercises = await database.fetch_all(query)

        exercise_list = []
        for ex in exercises:
            exercise_dict = dict(ex)
            # 关联创建者姓名
            if exercise_dict.get('created_by'):
                user_query = users_table.select().where(users_table.c.id == exercise_dict['created_by'])
                user = await database.fetch_one(user_query)
                exercise_dict['created_by_name'] = user['real_name'] if user else None
            exercise_list.append(exercise_dict)

        return ResponseModel(
            success=True,
            message="获取成功",
            data={
                "exercises": exercise_list,
                "total": total,
                "page": page,
                "page_size": page_size
            }
        )

    except (sa.exc.OperationalError, sa.exc.DatabaseError, KeyError, AttributeError) as e:
        import traceback
        logger.error(f"获取题目列表异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取题目列表失败: {str(e)}"
        )


@router.get("/exercises/{exercise_id}", summary="获取题目详情")
async def get_exercise_detail(
    exercise_id: int,
    current_user_id: int = Depends(get_current_user_id)
):
    """获取单个编程题目的详细信息"""
    try:
        query = coding_exercises_table.select().where(
            (coding_exercises_table.c.id == exercise_id) &
            (coding_exercises_table.c.is_active == True)
        )
        exercise = await database.fetch_one(query)

        if not exercise:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="题目不存在"
            )

        exercise_dict = dict(exercise)

        # 关联创建者姓名
        if exercise_dict.get('created_by'):
            user_query = users_table.select().where(users_table.c.id == exercise_dict['created_by'])
            user = await database.fetch_one(user_query)
            exercise_dict['created_by_name'] = user['real_name'] if user else None

        return ResponseModel(
            success=True,
            message="获取成功",
            data=exercise_dict
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.DatabaseError, KeyError, AttributeError) as e:
        import traceback
        logger.error(f"获取题目详情异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取题目详情失败: {str(e)}"
        )


@router.post("/exercises", summary="创建编程题目")
async def create_exercise(
    exercise: CodingExerciseCreate,
    current_user_id: int = Depends(get_current_user_id)
):
    """教师创建新编程题目（仅教师权限）"""
    try:
        # 验证教师权限
        user_query = users_table.select().where(users_table.c.id == current_user_id)
        user = await database.fetch_one(user_query)

        if not user or user['role'] != 'teacher':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="仅教师可以创建题目"
            )

        exercise_data = exercise.dict()
        exercise_data['created_by'] = current_user_id
        exercise_data['created_at'] = datetime.now()

        query = coding_exercises_table.insert().values(**exercise_data)
        exercise_id = await database.execute(query)

        return ResponseModel(
            success=True,
            message="题目创建成功",
            data={"exercise_id": exercise_id}
        )

    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError) as e:
        import traceback
        logger.error(f"创建题目异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建题目失败: {str(e)}"
        )


@router.put("/exercises/{exercise_id}", summary="更新编程题目")
async def update_exercise(
    exercise_id: int,
    exercise_update: CodingExerciseUpdate,
    current_user_id: int = Depends(get_current_user_id)
):
    """更新编程题目（仅创建者教师可修改）"""
    try:
        # 验证教师权限
        user_query = users_table.select().where(users_table.c.id == current_user_id)
        user = await database.fetch_one(user_query)

        exercise_query = coding_exercises_table.select().where(coding_exercises_table.c.id == exercise_id)
        exercise = await database.fetch_one(exercise_query)

        if not exercise:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="题目不存在"
            )

        if user['role'] != 'teacher' or exercise['created_by'] != current_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权限修改此题目"
            )

        # 更新非空字段
        update_data = {k: v for k, v in exercise_update.dict().items() if v is not None}
        update_data['updated_at'] = datetime.now()

        query = coding_exercises_table.update().where(
            coding_exercises_table.c.id == exercise_id
        ).values(**update_data)

        await database.execute(query)

        return ResponseModel(
            success=True,
            message="题目更新成功"
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError, TypeError) as e:
        import traceback
        logger.error(f"更新题目异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新题目失败: {str(e)}"
        )


@router.delete("/exercises/{exercise_id}", summary="删除编程题目")
async def delete_exercise(
    exercise_id: int,
    current_user_id: int = Depends(get_current_user_id)
):
    """软删除编程题目（仅创建者教师可删除）"""
    try:
        user_query = users_table.select().where(users_table.c.id == current_user_id)
        user = await database.fetch_one(user_query)

        exercise_query = coding_exercises_table.select().where(coding_exercises_table.c.id == exercise_id)
        exercise = await database.fetch_one(exercise_query)

        if not exercise:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="题目不存在"
            )

        if user['role'] != 'teacher' or exercise['created_by'] != current_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权限删除此题目"
            )

        # 软删除 - 标记为不活跃
        query = coding_exercises_table.update().where(
            coding_exercises_table.c.id == exercise_id
        ).values(is_active=False, updated_at=datetime.now())

        await database.execute(query)

        return ResponseModel(
            success=True,
            message="题目删除成功"
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError) as e:
        import traceback
        logger.error(f"删除题目异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除题目失败: {str(e)}"
        )


# ========== 提交记录相关API ==========

@router.get("/submissions", summary="获取代码提交记录")
async def get_submissions(
    exercise_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 20,
    current_user_id: int = Depends(get_current_user_id)
):
    """分页获取当前用户的代码提交历史"""
    try:
        query = code_submissions_table.select().where(
            code_submissions_table.c.user_id == current_user_id
        )

        if exercise_id:
            query = query.where(code_submissions_table.c.exercise_id == exercise_id)

        # 统计总数
        from sqlalchemy import func, select
        count_query = select(func.count()).select_from(query.alias())
        total = await database.fetch_val(count_query)

        # 分页查询
        query = query.order_by(code_submissions_table.c.submitted_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        submissions = await database.fetch_all(query)

        # 关联题目信息
        submission_list = []
        for sub in submissions:
            sub_dict = dict(sub)
            if sub_dict.get('exercise_id'):
                ex_query = coding_exercises_table.select().where(
                    coding_exercises_table.c.id == sub_dict['exercise_id']
                )
                exercise = await database.fetch_one(ex_query)
                sub_dict['exercise_title'] = exercise['title'] if exercise else None
            submission_list.append(sub_dict)

        return ResponseModel(
            success=True,
            message="获取成功",
            data={
                "submissions": submission_list,
                "total": total,
                "page": page,
                "page_size": page_size
            }
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.DatabaseError, KeyError, AttributeError) as e:
        import traceback
        logger.error(f"获取提交记录异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取提交记录失败: {str(e)}"
        )


@router.get("/submissions/{submission_id}", summary="获取提交详情")
async def get_submission_detail(
    submission_id: int,
    current_user_id: int = Depends(get_current_user_id)
):
    """获取单次代码提交的详细信息"""
    try:
        query = code_submissions_table.select().where(
            (code_submissions_table.c.id == submission_id) &
            (code_submissions_table.c.user_id == current_user_id)
        )
        submission = await database.fetch_one(query)

        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="提交记录不存在"
            )

        submission_dict = dict(submission)

        # 解析AI建议JSON
        if submission_dict.get('ai_suggestions'):
            try:
                submission_dict['ai_suggestions'] = json.loads(submission_dict['ai_suggestions'])
            except (json.JSONDecodeError, TypeError):
                pass

        # 关联题目信息
        if submission_dict.get('exercise_id'):
            ex_query = coding_exercises_table.select().where(
                coding_exercises_table.c.id == submission_dict['exercise_id']
            )
            exercise = await database.fetch_one(ex_query)
            submission_dict['exercise_title'] = exercise['title'] if exercise else None

        return ResponseModel(
            success=True,
            message="获取成功",
            data=submission_dict
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.DatabaseError, KeyError, AttributeError) as e:
        import traceback
        logger.error(f"获取提交详情异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取提交详情失败: {str(e)}"
        )


# ========== 代码草稿相关API ==========

@router.get("/drafts", summary="获取代码草稿列表")
async def get_drafts(
    exercise_id: Optional[int] = None,
    current_user_id: int = Depends(get_current_user_id)
):
    """获取当前用户保存的所有代码草稿"""
    try:
        query = code_drafts_table.select().where(
            code_drafts_table.c.user_id == current_user_id
        )

        if exercise_id:
            query = query.where(code_drafts_table.c.exercise_id == exercise_id)

        query = query.order_by(code_drafts_table.c.updated_at.desc())
        drafts = await database.fetch_all(query)

        return ResponseModel(
            success=True,
            message="获取成功",
            data={"drafts": [dict(draft) for draft in drafts]}
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.DatabaseError, KeyError, AttributeError) as e:
        import traceback
        logger.error(f"获取草稿列表异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取草稿列表失败: {str(e)}"
        )


@router.post("/drafts", summary="保存代码草稿")
async def save_draft(
    draft: CodeDraftCreate,
    current_user_id: int = Depends(get_current_user_id)
):
    """保存代码草稿（同一题目自动更新已有草稿）"""
    try:
        draft_data = draft.dict()
        draft_data['user_id'] = current_user_id
        draft_data['created_at'] = datetime.now()
        draft_data['updated_at'] = datetime.now()

        # 如果关联题目，检查是否已有草稿
        if draft.exercise_id:
            existing_query = code_drafts_table.select().where(
                (code_drafts_table.c.user_id == current_user_id) &
                (code_drafts_table.c.exercise_id == draft.exercise_id)
            )
            existing = await database.fetch_one(existing_query)

            if existing:
                # 更新已有草稿
                query = code_drafts_table.update().where(
                    code_drafts_table.c.id == existing['id']
                ).values(
                    code_content=draft.code_content,
                    language=draft.language,
                    updated_at=datetime.now()
                )
                await database.execute(query)
                draft_id = existing['id']
            else:
                # 创建新草稿
                query = code_drafts_table.insert().values(**draft_data)
                draft_id = await database.execute(query)
        else:
            # 无题目关联，直接创建新草稿
            query = code_drafts_table.insert().values(**draft_data)
            draft_id = await database.execute(query)

        return ResponseModel(
            success=True,
            message="草稿保存成功",
            data={"draft_id": draft_id}
        )

    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError) as e:
        import traceback
        logger.error(f"保存草稿异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存草稿失败: {str(e)}"
        )


@router.put("/drafts/{draft_id}", summary="更新代码草稿")
async def update_draft(
    draft_id: int,
    draft_update: CodeDraftUpdate,
    current_user_id: int = Depends(get_current_user_id)
):
    """更新指定代码草稿"""
    try:
        # 验证草稿所有权
        query = code_drafts_table.select().where(
            (code_drafts_table.c.id == draft_id) &
            (code_drafts_table.c.user_id == current_user_id)
        )
        draft = await database.fetch_one(query)

        if not draft:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="草稿不存在"
            )

        update_data = {k: v for k, v in draft_update.dict().items() if v is not None}
        update_data['updated_at'] = datetime.now()

        query = code_drafts_table.update().where(
            code_drafts_table.c.id == draft_id
        ).values(**update_data)

        await database.execute(query)

        return ResponseModel(
            success=True,
            message="草稿更新成功"
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError, TypeError) as e:
        import traceback
        logger.error(f"更新草稿异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新草稿失败: {str(e)}"
        )


@router.delete("/drafts/{draft_id}", summary="删除代码草稿")
async def delete_draft(
    draft_id: int,
    current_user_id: int = Depends(get_current_user_id)
):
    """删除指定代码草稿"""
    try:
        query = code_drafts_table.delete().where(
            (code_drafts_table.c.id == draft_id) &
            (code_drafts_table.c.user_id == current_user_id)
        )

        result = await database.execute(query)

        if result == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="草稿不存在"
            )

        return ResponseModel(
            success=True,
            message="草稿删除成功"
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError) as e:
        import traceback
        logger.error(f"删除草稿异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除草稿失败: {str(e)}"
        )


# ========== 编程统计相关API ==========

@router.get("/stats", summary="获取编程统计数据")
async def get_coding_stats(
    current_user_id: int = Depends(get_current_user_id)
):
    """获取当前用户的编程练习统计数据"""
    try:
        # 总提交次数
        total_submissions_query = """
            SELECT COUNT(*) FROM code_submissions WHERE user_id = :user_id
        """
        total_submissions = await database.fetch_val(
            total_submissions_query, {"user_id": current_user_id}
        )

        # 成功次数
        success_submissions_query = """
            SELECT COUNT(*) FROM code_submissions
            WHERE user_id = :user_id AND status = 'success'
        """
        success_count = await database.fetch_val(
            success_submissions_query, {"user_id": current_user_id}
        )

        # 平均执行时间
        avg_time_query = """
            SELECT AVG(execution_time) FROM code_submissions
            WHERE user_id = :user_id AND execution_time IS NOT NULL
        """
        avg_time = await database.fetch_val(avg_time_query, {"user_id": current_user_id})

        # 平均AI评分
        avg_score_query = """
            SELECT AVG(ai_score) FROM code_submissions
            WHERE user_id = :user_id AND ai_score IS NOT NULL
        """
        avg_score = await database.fetch_val(avg_score_query, {"user_id": current_user_id})

        # 语言分布
        language_dist_query = """
            SELECT programming_language, COUNT(*) as count
            FROM code_submissions
            WHERE user_id = :user_id AND programming_language IS NOT NULL
            GROUP BY programming_language
        """
        language_dist = await database.fetch_all(
            language_dist_query, {"user_id": current_user_id}
        )

        return ResponseModel(
            success=True,
            message="获取成功",
            data={
                "total_submissions": total_submissions or 0,
                "success_count": success_count or 0,
                "success_rate": round((success_count / total_submissions * 100), 2) if total_submissions > 0 else 0,
                "average_execution_time": round(avg_time, 3) if avg_time else 0,
                "average_ai_score": round(avg_score, 1) if avg_score else 0,
                "language_distribution": [{"language": row[0], "count": row[1]} for row in language_dist]
            }
        )

    except (sa.exc.OperationalError, sa.exc.DatabaseError, TypeError, ValueError) as e:
        import traceback
        logger.error(f"获取编程统计异常: {str(e)}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取统计数据失败: {str(e)}"
        )

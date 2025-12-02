"""
AI服务模块 - 基于原生OpenAI SDK
提供两个核心功能：
1. extract_information - 提取结构化信息
2. translate_text - 翻译文本
"""

import json
import logging
import time
from typing import Dict, Any, Optional, List

from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam

from app.models.prompt import Prompt
from app.config import settings

# 配置日志
logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """AI服务异常类"""

    pass


class OpenAIService:
    """AI服务类，基于原生OpenAI SDK提供通用的信息提取和文本翻译功能"""

    def __init__(self):
        """初始化AI服务"""
        # 初始化OpenAI客户端
        self.client = OpenAI(
            api_key=settings.openai_api_key, base_url=settings.openai_base_url
        )

        # 默认参数
        self.default_model = settings.openai_model
        self.temperature = settings.openai_temperature
        self.max_tokens = settings.openai_max_tokens
        self.rate_limit_delay = settings.openai_rate_limit_delay

        logger.info("AI服务初始化完成，使用默认模型: %s", self.default_model)

    def _rate_limit(self):
        """速率限制，避免API调用过频"""
        time.sleep(self.rate_limit_delay)

    def _make_api_call(
        self,
        messages: List[ChatCompletionMessageParam],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        response_format: Optional[Dict] = None,
        operation_name: str = "API call",
        max_retries: int = 2,
    ) -> str:
        """
        通用API调用逻辑，包含错误处理、速率限制和重试机制

        Args:
            messages: 聊天完成消息列表
            model: 使用的AI模型
            temperature: 生成温度
            response_format: 响应格式规范
            operation_name: 操作名称，用于日志记录
            max_retries: 最大重试次数（默认: 3）

        Returns:
            str: API响应内容

        Raises:
            AIServiceError: 所有重试后API调用仍失败
        """
        call_params = {
            "model": model or self.default_model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": (
                temperature if temperature is not None else self.temperature
            ),
        }
        if response_format:
            call_params["response_format"] = response_format

        logger.debug(f"调用OpenAI API，消息: {messages}")

        last_exception: Optional[Exception] = None
        last_error_details: Optional[Dict[str, Any]] = None

        for attempt in range(max_retries + 1):
            try:
                self._rate_limit()

                response = self.client.chat.completions.create(**call_params)
                result = response.choices[0].message.content

                if result is None:
                    raise AIServiceError("OpenAI API返回空响应")

                logger.info(
                    f"成功完成{operation_name}，使用模型 {model or self.default_model}"
                    + (f" (第{attempt + 1}次尝试)" if attempt > 0 else "")
                )
                return result

            except Exception as e:
                last_exception = e
                last_error_details = self._extract_error_details(e)
                detail_message = self._format_error_details(last_error_details)
                if attempt < max_retries:
                    wait_time = 2**attempt  # 指数退避: 1s, 2s, 4s, 8s
                    logger.warning(
                        f"{operation_name}第{attempt + 1}/{max_retries + 1}次尝试失败: {detail_message}。{wait_time}秒后重试..."
                    )
                    time.sleep(wait_time)
                else:
                    logger.error(
                        f"{operation_name}经过{max_retries + 1}次尝试后仍失败: {detail_message}"
                    )
                    break

        # 如果执行到这里，说明所有重试都失败了
        error_suffix = (
            self._format_error_details(last_error_details)
            if last_error_details
            else str(last_exception)
        )
        raise AIServiceError(
            f"{operation_name}经过{max_retries + 1}次尝试后仍失败: {error_suffix}"
        )

    def _extract_error_details(self, exc: Exception) -> Dict[str, Any]:
        """提取OpenAI异常中的详细错误信息，方便记录日志"""
        status_code = getattr(exc, "status_code", None)
        error_code = getattr(exc, "code", None)
        error_message = str(exc)
        metadata = None

        response = getattr(exc, "response", None)
        if response is not None:
            status_code = getattr(response, "status_code", status_code)
            try:
                payload = response.json()
            except Exception:
                payload = None

            if isinstance(payload, dict):
                error_obj = payload.get("error")
                if isinstance(error_obj, dict):
                    error_code = error_obj.get("code", error_code)
                    error_message = error_obj.get("message", error_message)
                    metadata = error_obj.get("metadata")

        fallback_error = getattr(exc, "error", None)
        if isinstance(fallback_error, dict):
            error_code = fallback_error.get("code", error_code)
            error_message = fallback_error.get("message", error_message)
            metadata = fallback_error.get("metadata", metadata)

        return {
            "status_code": status_code,
            "error_code": error_code,
            "error_message": error_message,
            "metadata": metadata,
        }

    def _format_error_details(self, details: Optional[Dict[str, Any]]) -> str:
        """将错误详情格式化为日志友好的字符串"""
        if not details:
            return "未知错误"

        parts = []
        status_code = details.get("status_code")
        error_code = details.get("error_code")
        error_message = details.get("error_message")
        metadata = details.get("metadata")

        if status_code is not None:
            parts.append(f"HTTP状态: {status_code}")
        if error_code is not None:
            parts.append(f"错误码: {error_code}")
        if error_message:
            parts.append(f"错误信息: {error_message}")
        if metadata:
            try:
                metadata_str = json.dumps(metadata, ensure_ascii=False)
            except (TypeError, ValueError):
                metadata_str = str(metadata)
            parts.append(f"附加信息: {metadata_str}")

        return "；".join(parts) if parts else "未知错误"

    def _parse_json_response(
        self, response: str, operation_name: str = "JSON解析"
    ) -> Dict[str, Any]:
        """
        解析JSON响应，包含错误处理

        Args:
            response: API响应字符串
            operation_name: 操作名称，用于日志

        Returns:
            Dict[str, Any]: 解析后的JSON对象

        Raises:
            AIServiceError: JSON解析失败
        """
        try:
            # 尝试直接解析
            return json.loads(response)
        except json.JSONDecodeError:
            # 如果直接解析失败，尝试提取JSON部分
            try:
                # 查找```json块
                if "```json" in response:
                    start = response.find("```json") + 7
                    end = response.find("```", start)
                    if end != -1:
                        json_str = response[start:end].strip()
                        return json.loads(json_str)

                # 查找{}块
                start = response.find("{")
                end = response.rfind("}") + 1
                if start != -1 and end > start:
                    json_str = response[start:end]
                    return json.loads(json_str)

                raise AIServiceError(
                    f"{operation_name}失败: 响应中未找到有效的JSON格式"
                )

            except json.JSONDecodeError as e:
                raise AIServiceError(f"{operation_name}失败: JSON格式错误 - {e}")

    def build_messages(
        self, system_prompt: str, user_prompt: str
    ) -> List[ChatCompletionMessageParam]:
        """
        构建标准的OpenAI消息格式

        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词

        Returns:
            消息列表，符合OpenAI API格式
        """
        messages = []

        # 添加系统消息（如果存在）
        if system_prompt and system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt.strip()})

        # 添加用户消息
        messages.append({"role": "user", "content": user_prompt.strip()})

        return messages

    async def get_prompt(self, genre: str, template_type: str) -> Optional[Prompt]:
        """
        从数据库获取提示词模板

        Args:
            genre: 小说类型（如"玄幻", "武侠", "通用"等）
            template_type: 模板类型（如"knowledge_extraction", "translation"等）

        Returns:
            Prompt对象或None
        """
        try:
            # 优先查找指定类型和体裁的模板
            template = await Prompt.filter(
                genre=genre, type=template_type, is_active=True
            ).first()

            # 如果找不到，尝试通用体裁的模板
            if not template:
                template = await Prompt.filter(
                    genre="通用", type=template_type, is_active=True
                ).first()

            if template:
                logger.debug(
                    "获取到提示词模板: %s (ID: %d)", template.name, template.id
                )
            else:
                logger.warning(
                    "未找到匹配的提示词模板: genre=%s, type=%s", genre, template_type
                )

            return template
        except Exception as e:
            logger.error("获取提示词模板失败: %s", str(e))
            return None

    async def extract_information(
        self,
        text: str,
        genre: str = "通用",
        template_type: str = "knowledge_extraction",
        template_variables: Dict[str, Any] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        提取结构化信息 - 基于原生OpenAI SDK，使用Jinja2模板渲染

        Args:
            text: 要处理的文本内容
            genre: 小说类型
            template_type: 模板类型
            template_variables: 模板变量（用于Jinja2模板渲染）
            model: 模型名称，可覆盖默认配置
            temperature: 温度参数，可覆盖默认配置
            max_tokens: 最大token数，可覆盖默认配置
            **kwargs: 其他参数（暂时忽略）

        Returns:
            提取的结构化信息（JSON格式）

        Raises:
            AIServiceError: 找不到合适的提示词模板或AI调用失败
        """
        try:
            # 获取提示词模板
            template = await self.get_prompt(genre, template_type)
            if not template:
                raise AIServiceError(
                    f"未找到匹配的提示词模板: genre={genre}, type={template_type}"
                )

            # 准备模板变量
            variables = template_variables or {}
            variables["text"] = text

            # 使用render_template方法渲染提示词模板
            system_prompt, user_prompt = template.render_template(variables)

            # 构建消息
            messages = self.build_messages(system_prompt, user_prompt)

            # 调用API获取响应
            response = self._make_api_call(
                messages=messages,
                model=model,
                temperature=temperature,
                response_format={"type": "json_object"},
                operation_name="信息提取",
            )

            # 解析JSON结果
            parsed_result = self._parse_json_response(response, "信息提取JSON解析")

            logger.info("信息提取完成: genre=%s, type=%s", genre, template_type)
            return parsed_result

        except Exception as e:
            error_msg = f"信息提取失败: {str(e)}"
            logger.error(error_msg)
            raise AIServiceError(error_msg)

    async def translate_text(
        self,
        source_text: str,
        genre: str = "通用",
        template_variables: Dict[str, Any] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> str:
        """
        翻译文本 - 基于原生OpenAI SDK，使用Jinja2模板渲染

        Args:
            source_text: 源文本
            genre: 小说类型
            template_variables: 模板变量（如术语表、角色信息等，用于Jinja2模板渲染）
            model: 模型名称，可覆盖默认配置
            temperature: 温度参数，可覆盖默认配置
            max_tokens: 最大token数，可覆盖默认配置
            **kwargs: 其他参数（暂时忽略）

        Returns:
            翻译后的文本

        Raises:
            AIServiceError: 找不到合适的翻译模板或AI调用失败
        """
        try:
            # 获取翻译模板
            template = await self.get_prompt(genre, "translation")
            if not template:
                raise AIServiceError(f"未找到翻译模板: genre={genre}, type=translation")

            # 准备模板变量
            variables = template_variables or {}
            variables.update({"source_text": source_text})

            # 使用render_template方法渲染翻译提示词
            system_prompt, user_prompt = template.render_template(variables)

            # 构建消息
            messages = self.build_messages(system_prompt, user_prompt)

            # 调用API获取响应
            response = self._make_api_call(
                messages=messages,
                model=model,
                temperature=temperature,
                operation_name="文本翻译",
            )

            logger.info("文本翻译完成。")
            return response.strip()

        except Exception as e:
            error_msg = f"文本翻译失败: {str(e)}"
            logger.error(error_msg)
            raise AIServiceError(error_msg)

    async def translate_with_specific_template(
        self,
        source_text: str,
        template_type: str,
        genre: str = "通用",
        template_variables: Dict[str, Any] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        operation_name: str = "翻译",
    ) -> str:
        """
        使用指定模板类型进行翻译 - 公共复用函数

        Args:
            source_text: 源文本
            template_type: 模板类型 (如: multilingual_first_round, multilingual_optimization)
            genre: 小说类型，默认"通用"
            template_variables: 模板变量
            model: AI模型名称
            temperature: 温度参数
            operation_name: 操作名称，用于日志

        Returns:
            str: 翻译结果

        Raises:
            AIServiceError: 找不到合适的模板或AI调用失败
        """
        try:
            # 从数据库获取指定类型的模板
            prompt_template = await self.get_prompt(genre, template_type)
            if not prompt_template:
                # 如果没有找到专用模板，尝试通用模板
                prompt_template = await self.get_prompt("通用", template_type)

            if not prompt_template:
                raise AIServiceError(f"未找到模板类型 '{template_type}' 的翻译模板")

            # 准备模板变量
            variables = template_variables or {}
            variables.update({"source_text": source_text})

            # 渲染模板
            system_prompt, user_prompt = prompt_template.render_template(variables)

            # 构建消息
            messages = self.build_messages(system_prompt, user_prompt)

            # 调用AI服务进行翻译
            response = self._make_api_call(
                messages=messages,
                model=model,
                temperature=temperature,
                operation_name=operation_name,
            )

            logger.info(f"{operation_name}完成。")
            return response.strip()

        except Exception as e:
            error_msg = f"{operation_name}失败: {str(e)}"
            logger.error(error_msg)
            raise AIServiceError(error_msg)

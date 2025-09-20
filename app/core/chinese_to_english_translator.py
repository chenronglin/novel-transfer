"""
中翻英翻译核心处理器
实现针对单个章节的中翻英翻译业务逻辑，无需缓存
"""

import logging
from typing import Dict, Any, Optional

from app.core.mark_annotator import annotate_chapter_text
from app.openai import OpenAIService
from app.models.translation import Translation
from app.models.chapter import Chapter

logger = logging.getLogger(__name__)


class ChineseToEnglishTranslator:
    """中翻英翻译处理器"""

    def __init__(self):
        # 初始化AI服务
        self.ai_service = OpenAIService()
        # 默认小说类型
        self.genre = "狼人小说"
        # 第一轮翻译模板类型
        self.first_round_template_type = "english_first_round"
        # 翻译优化模板类型
        self.optimization_template_type = "english_optimization"

    async def translate_chapter(
        self,
        project_id: str,
        chapter_number: int,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
        enable_optimization: bool = True,
    ) -> Dict[str, Any]:
        """
        翻译单个章节的主方法

        Args:
            project_id: 项目ID
            chapter_number: 章节号
            ai_model: AI模型名称
            temperature: AI模型温度参数
            enable_optimization: 是否启用第二轮优化

        Returns:
            Dict[str, Any]: 翻译结果，包含多个阶段的结果
        """
        logger.info(f"开始翻译章节 {chapter_number}，项目ID: {project_id}")

        try:
            chapter = await Chapter.get(project_id=project_id, chapter_number=chapter_number)

            # 步骤1: 获取上下文提示词
            context_prompt = await chapter.get_context_prompt()
            logger.info(f"获取上下文提示词成功，长度: {len(context_prompt)} 字符")

            # 步骤2: 标注文本(替换名字和术语为英文)
            annotated_text = await self._annotate_text(chapter.original_text, project_id)

            # 步骤3: 第一轮翻译
            first_translation = await self._first_round_translation(
                annotated_text,
                context_prompt,
                ai_model,
                temperature
            )

            # 立即检查第一轮翻译质量
            original_length = len(chapter.original_text)
            first_translation_length = len(first_translation.strip()) if first_translation else 0

            # 如果翻译结果为空或长度低于原文的10%，判断为翻译失败
            translation_failed = False
            if first_translation_length == 0:
                logger.error("第一轮翻译结果为空，判断为翻译失败")
                translation_failed = True
            elif first_translation_length < original_length * 0.1:
                logger.error(f"第一轮翻译长度({first_translation_length})低于原文长度({original_length})的10%，判断为翻译失败")
                translation_failed = True

            # 立即保存第一轮翻译结果
            translation_status = "failed" if translation_failed else "first_round_completed"

            translation_record = await self._save_translation_result(
                chapter_id=chapter.id,
                first_translation=first_translation,
                optimized_translation=None,
                final_translation=first_translation if not translation_failed else "",
                target_language="en",
                ai_model=ai_model,
                status=translation_status,
            )

            result = {
                "chapter_number": chapter_number,
                "original_text": chapter.original_text,
                "annotated_text": annotated_text,
                "first_translation": first_translation,
                "context_prompt": context_prompt,
                "optimization_enabled": enable_optimization,
                "translation_failed": translation_failed,
                "translation_record_id": translation_record.id,
            }

            # 如果第一轮翻译失败，直接返回不进行优化
            if translation_failed:
                result["final_translation"] = ""
                result["error_message"] = "第一轮翻译失败，翻译结果质量不符合要求"
                logger.error(f"章节 {chapter_number} 翻译失败")
                return result

            # 步骤4: 第二轮优化(可选，仅在第一轮翻译成功时执行)
            optimized_translation = None
            if enable_optimization:
                try:
                    optimized_translation = await self._optimize_translation(
                        chapter.original_text,
                        first_translation,
                        context_prompt,
                        ai_model,
                        temperature,
                    )
                    result["optimized_translation"] = optimized_translation
                    result["final_translation"] = optimized_translation

                    # 更新翻译记录，添加优化结果
                    await self._update_translation_with_optimization(
                        translation_record.id,
                        optimized_translation,
                        ai_model,
                    )

                except Exception as opt_error:
                    logger.warning(f"第二轮优化失败，使用第一轮翻译结果: {str(opt_error)}")
                    result["final_translation"] = first_translation
            else:
                result["final_translation"] = first_translation
                # 更新翻译记录状态为已完成
                await self._finalize_translation_record(translation_record.id, first_translation)

            logger.info(f"章节 {chapter_number} 翻译完成")
            return result

        except Exception as e:
            logger.error(f"翻译章节 {chapter_number} 失败: {str(e)}")
            raise Exception(f"翻译失败: {str(e)}")


    async def _annotate_text(self, text: str, project_id: str) -> str:
        """
        标注文本，将名字和术语替换为英文

        Args:
            text: 原始文本
            project_id: 项目ID

        Returns:
            str: 标注后的文本
        """
        logger.info("开始标注文本中的名字和术语")

        try:
            annotated_text = await annotate_chapter_text(text, project_id)
            logger.info("文本标注完成")
            return annotated_text
        except Exception as e:
            logger.error(f"文本标注失败: {str(e)}")
            # 如果标注失败，返回原文本
            return text

    async def _first_round_translation(
        self,
        annotated_text: str,
        context_prompt: str,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
    ) -> str:
        """
        第一轮翻译 - 使用translate_with_specific_template函数

        Args:
            annotated_text: 标注后的文本
            context_prompt: 上下文提示词
            ai_model: AI模型名称
            temperature: AI模型温度参数

        Returns:
            str: 第一轮翻译结果
        """
        logger.info("开始第一轮翻译")

        try:
            # 准备模板变量
            template_variables = {
                "context": context_prompt,
                "annotated_text": annotated_text,
                "source_text": annotated_text,  # 为了兼容性
                "genre": self.genre,
            }

            # 使用公共的模板翻译函数
            response = await self.ai_service.translate_with_specific_template(
                source_text=annotated_text,
                template_type=self.first_round_template_type,
                genre=self.genre,
                template_variables=template_variables,
                model=ai_model,
                temperature=temperature,
                operation_name="中翻英第一轮翻译",
            )

            logger.info("第一轮翻译完成")
            return response.strip()

        except Exception as e:
            logger.error(f"第一轮翻译失败: {str(e)}")
            raise Exception(f"翻译失败: {str(e)}") from e

    async def _optimize_translation(
        self,
        original_text: str,
        first_translation: str,
        context_prompt: str,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
    ) -> str:
        """
        第二轮优化翻译 - 使用translate_with_specific_template函数

        Args:
            original_text: 原始中文文本
            first_translation: 第一轮翻译结果
            context_prompt: 上下文提示词
            ai_model: AI模型名称
            temperature: AI模型温度参数

        Returns:
            str: 优化后的翻译结果
        """
        logger.info("开始第二轮翻译优化")

        try:
            # 准备模板变量（包含第一轮翻译结果用于优化）
            template_variables = {
                "context": context_prompt,
                "original_text": original_text,
                "first_translation": first_translation,
                "source_text": first_translation,  # 优化第一轮翻译结果
                "genre": self.genre,
            }

            # 使用公共的模板翻译函数
            response = await self.ai_service.translate_with_specific_template(
                source_text=first_translation,  # 优化第一轮翻译结果
                template_type=self.optimization_template_type,
                genre=self.genre,
                template_variables=template_variables,
                model=ai_model,
                temperature=temperature,
                operation_name="中翻英第二轮优化",
            )

            logger.info("第二轮翻译优化完成")
            return response.strip()

        except Exception as e:
            logger.error(f"第二轮优化失败: {str(e)}")
            # 如果优化失败，返回第一轮翻译结果
            return first_translation

    async def _save_translation_result(
        self,
        chapter_id: int,
        first_translation: str,
        optimized_translation: Optional[str],
        final_translation: str,
        target_language: str,
        ai_model: str,
        status: str = "completed",
    ) -> Translation:
        """
        保存翻译结果到数据库

        Args:
            chapter_id: 章节ID
            first_translation: 第一轮翻译结果
            optimized_translation: 第二轮优化结果(可选)
            final_translation: 最终翻译结果
            target_language: 目标语言代码
            ai_model: AI模型名称
            status: 翻译状态

        Returns:
            Translation: 保存的翻译记录
        """
        logger.info(f"保存翻译结果到数据库，章节ID: {chapter_id}, 目标语言: {target_language}, 状态: {status}")

        try:
            # 检查是否已存在翻译记录
            translation = await Translation.filter(chapter_id=chapter_id, target_language=target_language).first()

            if translation:
                # 更新现有记录
                translation.first_round_translation = first_translation
                if optimized_translation:
                    translation.optimized_translation = optimized_translation
                translation.translated_text = final_translation
                translation.translation_model = ai_model
                translation.status = status
                await translation.save()
                logger.info(f"更新现有翻译记录，ID: {translation.id}")
            else:
                # 创建新记录
                translation = await Translation.create(
                    chapter_id=chapter_id,
                    target_language=target_language,
                    first_round_translation=first_translation,
                    optimized_translation=optimized_translation,
                    translated_text=final_translation,
                    translation_model=ai_model,
                    status=status,
                )
                logger.info(f"创建新翻译记录，ID: {translation.id}")

            return translation

        except Exception as e:
            logger.error(f"保存翻译结果失败: {str(e)}")
            raise Exception(f"保存翻译结果失败: {str(e)}")

    async def _update_translation_with_optimization(
        self,
        translation_id: int,
        optimized_translation: str,
        ai_model: str,
    ) -> None:
        """
        更新翻译记录，添加优化结果

        Args:
            translation_id: 翻译记录ID
            optimized_translation: 优化翻译结果
            ai_model: AI模型名称
        """
        try:
            translation = await Translation.get(id=translation_id)
            translation.optimized_translation = optimized_translation
            translation.translated_text = optimized_translation  # 最终翻译使用优化结果
            translation.translation_model = ai_model
            translation.status = "completed"
            await translation.save()
            logger.info(f"更新翻译记录 {translation_id} 的优化结果")
        except Exception as e:
            logger.error(f"更新翻译记录优化结果失败: {str(e)}")
            raise

    async def _finalize_translation_record(
        self,
        translation_id: int,
        final_translation: str,
    ) -> None:
        """
        完成翻译记录，将状态设为已完成

        Args:
            translation_id: 翻译记录ID
            final_translation: 最终翻译结果
        """
        try:
            translation = await Translation.get(id=translation_id)
            translation.translated_text = final_translation
            translation.status = "completed"
            await translation.save()
            logger.info(f"完成翻译记录 {translation_id}")
        except Exception as e:
            logger.error(f"完成翻译记录失败: {str(e)}")
            raise


# 创建全局翻译器实例
translator = ChineseToEnglishTranslator()

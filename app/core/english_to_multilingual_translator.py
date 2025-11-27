"""
英译多语言翻译核心处理器
实现针对单个章节的英文到多语言（德语、法语、意大利语、西班牙语、葡萄牙语）翻译业务逻辑
"""

import logging
from typing import Dict, Any, Optional

from app.openai import OpenAIService
from app.models.translation import Translation
from app.models.chapter import Chapter

logger = logging.getLogger(__name__)


class EnglishToMultilingualTranslator:
    """英译多语言翻译处理器"""

    def __init__(self):
        # 初始化AI服务
        self.ai_service = OpenAIService()
        # 默认小说类型
        self.genre = "狼人小说"
        # 第一轮翻译模板类型
        self.first_round_template_type = "multilingual_first_round"
        # 翻译优化模板类型
        self.optimization_template_type = "multilingual_optimization"

        # 语言信息映射
        self.language_info = {
            "de": {
                "name": "德语",
                "country_adjective": "德国",
                "reader_description": "德语读者",
                "code": "de-DE",
                "specific_instruction": '- 在翻译时优先构建严谨的句子框架，以避免英语直译造成的语序混乱或不协调感；- 利用复合词的灵活性来浓缩描述，增强叙述的紧凑性和神秘深度；- 注意性别和格的精确匹配，以保持德语的逻辑精确性，避免模糊；- 对话中融入区域性口语变体，但始终确保动词位置的规则性；- 通过从句嵌套构建渐进悬念，但控制嵌套深度以防阅读疲劳；- 对话用»«引导，不要用""。',
            },
            "fr": {
                "name": "法语",
                "country_adjective": "法国",
                "reader_description": "法语读者",
                "code": "fr-FR",
                "specific_instruction": '- 在翻译时注重形态和谐，避免英语的简略导致的不协调；- 利用法语的连词丰富性来营造流畅的叙述链条，增强狼人主题的感性神秘感；- 同时通过拟人化和抽象表达转化英语的直接描述为更诗意的张力。- 注意介词的精确选择，以反映细微的情感 nuance；- 对话中融入口语缩写和省略，但保持动词一致性；- 对话用—引导，不要用""。',
            },
            "it": {
                "name": "意大利语",
                "country_adjective": "意大利",
                "reader_description": "意大利语读者",
                "code": "it-IT",
                "specific_instruction": '- 在翻译时强调变位的生动性，避免英语的静态表达导致的单调；- 利用意大利语的元音和谐和重复结构来注入节奏感，增强狼人主题的激情张力；- 同时通过灵活的从句连接营造情感层层递进的戏剧效果；- 注意区域性词汇变体，以反映角色多样性，但保持整体的语音流畅；- 对话中融入感叹和省略主语的口语习惯，以适应意大利读者的叙述偏好；- 对话用«»引导，不要用""。',
            },
            "es": {
                "name": "西班牙语",
                "country_adjective": "西班牙",
                "reader_description": "西班牙语读者",
                "code": "es-ES",
                "specific_instruction": '- 翻译时优先选择合适的动词形式，避免英语的模糊导致的情感失真；- 利用西班牙语的副词和连接词多样性来维持叙述的动态流畅；- 通过前置宾语结构注入直接的张力冲击；- 注意拉美 vs. 欧洲变体的口语差异，以匹配读者语境，但确保形态的一致性；- 对话中融入习语和缩写，以适应西班牙读者对亲切活力的期待。- 对话用—引导，不要用""。',
            },
            "pt": {
                "name": "葡萄牙语",
                "country_adjective": "葡萄牙",
                "reader_description": "葡萄牙语读者",
                "code": "pt-PT",
                "specific_instruction": '- 在翻译时注重语音旋律的和谐，避免英语的硬朗导致的生涩；- 利用葡萄牙语的重复和缩写形式来注入温暖的口语韵味；- 通过“que”从句的柔和连接营造情感的渐进深度；- 注意变体的选择，以匹配读者亲和力，但保持语法一致；- 对话用—引导，不要用""。',
            },
        }

    async def translate_chapter(
        self,
        project_id: int,
        chapter_number: int,
        target_language: str,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
        enable_optimization: bool = True,
    ) -> Dict[str, Any]:
        """
        翻译单个章节的主方法

        Args:
            project_id: 项目ID
            chapter_number: 章节号
            target_language: 目标语言代码 (如: de, fr, it, es, pt)
            ai_model: AI模型名称
            temperature: AI模型温度参数
            enable_optimization: 是否启用第二轮优化

        Returns:
            Dict[str, Any]: 翻译结果，包含多个阶段的结果
        """
        logger.info(
            f"开始翻译章节 {chapter_number} 到 {target_language}，项目ID: {project_id}"
        )

        try:
            chapter = await Chapter.get(
                project_id=project_id, chapter_number=chapter_number
            )

            # 步骤1: 第一轮翻译（直接使用章节的英文原文）
            first_translation = await self._first_round_translation(
                chapter.original_text,
                target_language,
                project_id,
                ai_model,
                temperature,
            )

            # 立即检查第一轮翻译质量
            original_length = len(chapter.original_text)
            first_translation_length = (
                len(first_translation.strip()) if first_translation else 0
            )

            # 如果翻译结果为空或长度低于原文的10%，判断为翻译失败
            translation_failed = False
            if first_translation_length == 0:
                logger.error("第一轮翻译结果为空，判断为翻译失败")
                translation_failed = True
            elif first_translation_length < original_length * 0.1:
                logger.error(
                    f"第一轮翻译长度({first_translation_length})低于原文长度({original_length})的10%，判断为翻译失败"
                )
                translation_failed = True

            # 立即保存第一轮翻译结果
            chapter_obj = await Chapter.get(
                project_id=project_id, chapter_number=chapter_number
            )
            translation_status = (
                "failed" if translation_failed else "first_round_completed"
            )

            translation_record = await self._save_translation_result(
                chapter_id=chapter_obj.id,
                first_translation=first_translation,
                optimized_translation=None,
                final_translation=first_translation if not translation_failed else "",
                target_language=target_language,
                ai_model=ai_model,
                status=translation_status,
            )

            result = {
                "chapter_number": chapter_number,
                "original_text": chapter.original_text,
                "target_language": target_language,
                "first_translation": first_translation,
                "optimization_enabled": enable_optimization,
                "translation_failed": translation_failed,
                "translation_record_id": translation_record.id,
            }

            # 如果第一轮翻译失败，直接返回不进行优化
            if translation_failed:
                result["final_translation"] = ""
                result["error_message"] = "第一轮翻译失败，翻译结果质量不符合要求"
                logger.error(f"章节 {chapter_number} 翻译到 {target_language} 失败")
                return result

            # 步骤2: 第二轮优化(可选，仅在第一轮翻译成功时执行)
            optimized_translation = None
            if enable_optimization:
                try:
                    optimized_translation = await self._optimize_translation(
                        chapter.original_text,
                        first_translation,
                        target_language,
                        project_id,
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
                    logger.warning(
                        f"第二轮优化失败，使用第一轮翻译结果: {str(opt_error)}"
                    )
                    result["final_translation"] = first_translation
            else:
                result["final_translation"] = first_translation
                # 更新翻译记录状态为已完成
                await self._finalize_translation_record(
                    translation_record.id, first_translation
                )

            logger.info(f"章节 {chapter_number} 翻译到 {target_language} 完成")
            return result

        except Exception as e:
            logger.error(
                f"翻译章节 {chapter_number} 到 {target_language} 失败: {str(e)}"
            )
            raise Exception(f"翻译失败: {str(e)}")

    async def _first_round_translation(
        self,
        english_text: str,
        target_language: str,
        project_id: int,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
    ) -> str:
        """
        第一轮翻译 - 使用translate_text函数并指定模板类型

        Args:
            english_text: 英文原文
            target_language: 目标语言代码
            project_id: 项目ID
            ai_model: AI模型名称
            temperature: AI模型温度参数

        Returns:
            str: 第一轮翻译结果
        """
        logger.info(f"开始第一轮翻译到 {target_language}")

        try:
            # 获取语言信息
            lang_info = self.language_info.get(target_language)
            if not lang_info:
                raise Exception(f"不支持的目标语言: {target_language}")

            # 准备模板变量
            template_variables = {
                "lang_info": lang_info,
                "english_text": english_text,
                "target_language": lang_info["code"],
                "target_language_name": lang_info["name"],
                "specific_instruction": lang_info["specific_instruction"],
                "genre": self.genre,
            }

            # 使用公共的模板翻译函数
            response = await self.ai_service.translate_with_specific_template(
                source_text=english_text,
                template_type=self.first_round_template_type,
                genre=self.genre,
                template_variables=template_variables,
                model=ai_model,
                temperature=temperature,
                operation_name=f"英文到{lang_info['name']}第一轮翻译",
            )

            logger.info(f"第一轮翻译到 {target_language} 完成")
            return response.strip()

        except Exception as e:
            logger.error(f"第一轮翻译到 {target_language} 失败: {str(e)}")
            raise Exception(f"翻译失败: {str(e)}") from e

    async def _optimize_translation(
        self,
        english_text: str,
        first_translation: str,
        target_language: str,
        project_id: int,
        ai_model: str = "gpt-5-mini",
        temperature: float = 0.7,
    ) -> str:
        """
        第二轮优化翻译 - 使用translate_text函数并指定模板类型

        Args:
            english_text: 原始英文文本
            first_translation: 第一轮翻译结果
            target_language: 目标语言代码
            project_id: 项目ID
            ai_model: AI模型名称
            temperature: AI模型温度参数

        Returns:
            str: 优化后的翻译结果
        """
        logger.info(f"开始第二轮翻译优化到 {target_language}")

        try:
            # 获取语言信息
            lang_info = self.language_info.get(target_language)
            if not lang_info:
                raise Exception(f"不支持的目标语言: {target_language}")

            # 准备模板变量（包含第一轮翻译结果用于优化）
            template_variables = {
                "lang_info": lang_info,
                "english_text": english_text,
                "first_translation": first_translation,
                "target_language": lang_info["code"],
                "target_language_name": lang_info["name"],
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
                operation_name=f"英文到{lang_info['name']}第二轮优化",
            )

            logger.info(f"第二轮翻译优化到 {target_language} 完成")
            return response.strip()

        except Exception as e:
            logger.error(f"第二轮优化到 {target_language} 失败: {str(e)}")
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
        保存翻译结果到数据库（使用原子操作避免并发冲突）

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
        logger.info(
            f"保存翻译结果到数据库，章节ID: {chapter_id}, 目标语言: {target_language}, 状态: {status}"
        )

        try:
            # 使用 get_or_create 原子操作，避免并发插入冲突
            translation, created = await Translation.get_or_create(
                chapter_id=chapter_id,
                target_language=target_language,
                defaults={
                    "first_round_translation": first_translation,
                    "optimized_translation": optimized_translation,
                    "translated_text": final_translation,
                    "translation_model": ai_model,
                    "status": status,
                },
            )

            if not created:
                # 记录已存在，更新字段
                translation.first_round_translation = first_translation
                if optimized_translation:
                    translation.optimized_translation = optimized_translation
                translation.translated_text = final_translation
                translation.translation_model = ai_model
                translation.status = status
                await translation.save()
                logger.info(f"更新现有翻译记录，ID: {translation.id}")
            else:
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
translator = EnglishToMultilingualTranslator()

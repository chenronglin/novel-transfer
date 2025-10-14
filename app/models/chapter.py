"""
章节模型
"""

from tortoise import fields
from .base import BaseModel
from .translation import Translation


class Chapter(BaseModel):
    """
    章节表
    存储切分后的章节内容，包含概要、出场人物和术语信息
    """

    # 主键字段 - 自增整数
    id = fields.IntField(pk=True, description="章节ID")

    # 项目关联字段
    project = fields.ForeignKeyField("models.Project", related_name="chapters", description="所属项目")

    # 章节基本信息
    chapter_number = fields.IntField(description="章节序号")
    title = fields.CharField(max_length=500, null=True, description="章节标题")

    # 章节内容
    original_text = fields.TextField(description="原文内容")
    summary = fields.TextField(null=True, description="章节概要")

    # 章节统计信息
    word_count = fields.IntField(null=True, description="章节字数")

    # 关联关系
    translations: fields.ReverseRelation["Translation"]

    class Meta:
        table = "chapters"
        # 索引定义：提升导出和查询性能
        indexes = [
            # 单字段索引：按项目查询章节
            ("project_id",),
            # 复合索引：按项目查询并按章节号排序（用于导出）
            ("project_id", "chapter_number"),
        ]

    async def fetch_translated_languages(self) -> list[str]:
        """获取已完成翻译的语种列表"""
        translations = await Translation.filter(
            chapter_id=self.id,
            status="completed",
        ).values_list("target_language", flat=True)
        languages = sorted({language for language in translations if language})
        # 缓存结果以便后续使用
        self.translated_languages = languages  # type: ignore[attr-defined]
        return languages

    async def get_context_prompt(self) -> str:
        """
        构建完整的翻译上下文提示词

        Returns:
            str: 完整的上下文提示词
        """
        # 加载项目关联数据
        await self.fetch_related("project")

        prompt_parts = []

        # 1. 基本项目信息
        prompt_parts.append(f"## 要翻译的章节 (Chapter: {self.chapter_number})")

        # 2. 翻译规则 - 从项目的相关规则表获取
        if self.project:
            from .rule import Rule

            rules = await Rule.filter(project_id=self.project.id).all()
            if rules:
                prompt_parts.append("\n## 翻译规则 (Translation Rules)")
                prompt_parts.append("请严格遵循以下翻译规则：")
                for rule in rules:
                    prompt_parts.append(f"- {rule.rule_type}: {rule.rule_content}")

        # 3. 角色信息和映射 - 从项目的角色表获取
        if self.project:
            from .character import Character

            characters = await Character.filter(project_id=self.project.id).all()
            if characters:
                prompt_parts.append("\n## 角色翻译映射 (Character Translation Mapping)")
                prompt_parts.append("以下角色名称已翻译成英文，请保持原样不翻译：")

                # 只提供英文名称，移除其他信息
                for char in characters:
                    if char.translation:
                        prompt_parts.append(f"- {char.translation}")

        # 4. 术语翻译映射 - 从项目的术语表获取
        if self.project:
            from .terminology import Terminology

            terminologies = await Terminology.filter(project_id=self.project.id).all()
            if terminologies:
                prompt_parts.append("\n## 术语翻译映射 (Terminology Translation Mapping)")
                prompt_parts.append("以下专业术语标记已翻译成英文，请保持原样不翻译：")
                for term in terminologies:
                    if term.term and term.translation:
                        term_info = f"- {term.translation}"
                        if term.description:
                            term_info += f" ({term.description})"
                        prompt_parts.append(term_info)

        # 5. 世界观设定
        if self.project and self.project.world_views:
            world_view = self.project.world_views
            prompt_parts.append("\n## 世界观设定 (World Setting)")
            prompt_parts.append("请基于以下世界观设定进行翻译：")

            if world_view.get("background"):
                prompt_parts.append(f"**背景**: {world_view['background']}")

            if world_view.get("magic_system"):
                prompt_parts.append(f"**魔法系统**: {world_view['magic_system']}")

            if world_view.get("world_rules"):
                prompt_parts.append(f"**世界规则**: {world_view['world_rules']}")

            if world_view.get("culture"):
                prompt_parts.append(f"**文化背景**: {world_view['culture']}")

            if world_view.get("technology_level"):
                prompt_parts.append(f"**科技水平**: {world_view['technology_level']}")

        # 6. 前面章节信息（用于保持翻译一致性）
        previous_chapters_info = []
        # 第一章不显示前面章节信息
        if self.chapter_number > 1 and self.project:
            # 获取前面已完成的章节（最多3章）
            previous_chapters_info = await Chapter.filter(project_id=self.project.id, chapter_number__lt=self.chapter_number).limit(3).all()

        if previous_chapters_info:
            prompt_parts.append("\n## 前面章节信息 (Previous Chapters Context)")
            prompt_parts.append("为保持翻译一致性，请参考前面章节的关键信息：")
            for chapter_info in previous_chapters_info:
                if chapter_info.summary:
                    chapter_title = chapter_info.title or f"第{chapter_info.chapter_number}章"
                    prompt_parts.append(f"- {chapter_title}: {chapter_info.summary}")

        return "\n".join(prompt_parts)

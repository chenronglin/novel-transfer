"""
提示词模板模型
支持Jinja2模板语法和详细的变量定义
"""

from tortoise import fields
from .base import BaseModel


class Prompt(BaseModel):
    """
    提示词模板表
    存储AI翻译使用的提示词模板，支持Jinja2语法
    """

    # 主键字段 - 自增整数
    id = fields.IntField(pk=True, description="提示词模板ID")

    # 模板基本信息
    name = fields.CharField(max_length=200, description="模板名称")
    genre = fields.CharField(max_length=100, description="小说类型（狼人文、黑帮文、霸总文 等）")
    type = fields.CharField(max_length=50, description="提示词类型")

    # 模板内容 - 分离系统提示词和用户提示词
    system_prompt = fields.TextField(null=True, description="系统提示词 - 定义AI的角色、规则和行为准则")
    content = fields.TextField(description="用户提示词 - Jinja2模板内容，包含具体的任务指令")

    # 变量定义 - 详细的变量定义（包含类型、描述、默认值等）
    variables = fields.JSONField(description="详细的变量定义")

    # 版本和元信息
    template_version = fields.CharField(max_length=20, default="1.0.0", description="模板版本号")
    tags = fields.JSONField(null=True, description="标签数组，便于分类和搜索")
    description = fields.TextField(null=True, description="模板描述")

    # 状态字段
    is_active = fields.BooleanField(default=True, description="是否启用")

    # 创建者信息
    created_by = fields.CharField(max_length=50, null=True, description="创建者")

    class Meta:
        table = "prompts"

    def validate_variables(self, input_variables: dict) -> tuple:
        """验证输入变量是否符合模板要求（计算字段）

        Returns:
            tuple: (is_valid: bool, errors: list)
        """
        errors = []

        if not self.variables:
            return True, []

        # 检查必需变量
        for var_name, var_def in self.variables.items():
            if var_def.get("required", False) and var_name not in input_variables:
                errors.append(f"缺少必需变量: {var_name}")
                continue

            if var_name in input_variables:
                value = input_variables[var_name]
                var_type = var_def.get("type", "string")

                # 基本类型检查
                if var_type == "string" and not isinstance(value, str):
                    errors.append(f"变量 {var_name} 应为字符串类型")
                elif var_type == "object" and not isinstance(value, dict):
                    errors.append(f"变量 {var_name} 应为对象类型")
                elif var_type == "array" and not isinstance(value, list):
                    errors.append(f"变量 {var_name} 应为数组类型")

        return len(errors) == 0, errors

    def render_template(self, variables: dict) -> tuple:
        """渲染Jinja2模板（计算字段）

        Returns:
            tuple: (system_prompt: str, user_prompt: str)
        """
        try:
            from jinja2 import Template

            # 验证变量
            is_valid, errors = self.validate_variables(variables)
            if not is_valid:
                raise ValueError(f"变量验证失败: {', '.join(errors)}")

            # 添加默认值
            final_variables = {}
            if self.variables:
                for var_name, var_def in self.variables.items():
                    if var_name in variables:
                        final_variables[var_name] = variables[var_name]
                    elif "default" in var_def:
                        final_variables[var_name] = var_def["default"]

            # 渲染系统提示词（如果存在）
            system_prompt_rendered = ""
            if self.system_prompt:
                system_template = Template(self.system_prompt)
                system_prompt_rendered = system_template.render(**final_variables)

            # 渲染用户提示词模板
            user_template = Template(self.content)
            user_prompt_rendered = user_template.render(**final_variables)

            return system_prompt_rendered, user_prompt_rendered

        except Exception as e:
            raise ValueError(f"模板渲染失败: {str(e)}")

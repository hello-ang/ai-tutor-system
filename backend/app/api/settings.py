from fastapi import APIRouter, Depends, HTTPException
from typing import List, Dict, Any
from app.core.database import get_db, system_settings_table
from app.utils.security import get_current_user
from pydantic import BaseModel
import sqlalchemy as sa

router = APIRouter()

# 仅允许管理员读写的系统配置字段（业务级敏感配置）
ALLOWED_SETTING_KEYS = {
    "DEEPSEEK_API_KEY", "OPENROUTER_API_KEY",
    "LOGIN_BARRAGE_TEXT", "STUDENT_BLOCKED_NOTICE",
    "TEACHER_BLOCKED_NOTICE", "FORGOT_PASSWORD_NOTICE",
    "AI_PROVIDER", "DEEPSEEK_BASE_URL",
    "OPENROUTER_BASE_URL", "AI_MODEL",
}


def _require_admin(current_user=Depends(get_current_user)):
    """仅允许管理员访问敏感系统配置"""
    # 中括号访问以同时兼容 Record 与 dict
    if current_user['role'] != "admin":
        raise HTTPException(
            status_code=403,
            detail="仅管理员可访问系统配置"
        )
    return current_user


class SettingItem(BaseModel):
    setting_key: str
    setting_value: str
    description: str | None = None

class SettingsUpdate(BaseModel):
    settings: List[SettingItem]

@router.get("/public", response_model=List[SettingItem])
async def get_public_settings(db=Depends(get_db)):
    """获取前端不需要登录即可访问的公开系统配置（如登录弹幕、通知等）"""
    public_keys = [
        "LOGIN_BARRAGE_TEXT", 
        "STUDENT_BLOCKED_NOTICE", 
        "TEACHER_BLOCKED_NOTICE",
        "FORGOT_PASSWORD_NOTICE"
    ]
    query = system_settings_table.select().where(system_settings_table.c.setting_key.in_(public_keys))
    rows = await db.fetch_all(query)
    
    existing_keys = {row["setting_key"]: dict(row) for row in rows}
    
    default_values = {
        "LOGIN_BARRAGE_TEXT": "欢迎来到数字媒体学院AI智学平台！|想体验AI助手？快联系您的授课教师吧|新学期新气象，AI伴您同行",
        "STUDENT_BLOCKED_NOTICE": "您的密码错误次数过多已被锁定，请联系您的任课教师重置密码。",
        "TEACHER_BLOCKED_NOTICE": "您的密码错误次数过多已被锁定，请联系实验中心管理员处理。",
        "FORGOT_PASSWORD_NOTICE": "请联系实验中心管理员重置密码"
    }
    
    results = []
    for key in public_keys:
        if key in existing_keys:
            results.append(existing_keys[key])
        else:
            results.append({
                "setting_key": key,
                "setting_value": default_values[key],
                "description": f"{key} 公共配置"
            })
    return results

@router.get("/", response_model=List[SettingItem])
async def get_settings(db=Depends(get_db), _admin=Depends(_require_admin)):
    """获取所有系统配置（仅管理员）"""
    query = system_settings_table.select()
    rows = await db.fetch_all(query)
    # 填充默认值，如果数据库里没有
    default_keys = list(ALLOWED_SETTING_KEYS)
    existing_keys = {row["setting_key"]: dict(row) for row in rows}

    results = []
    for key in default_keys:
        if key in existing_keys:
            results.append(existing_keys[key])
        else:
            results.append({
                "setting_key": key,
                "setting_value": "",
                "description": f"{key} 配置"
            })
    return results

@router.put("/")
async def update_settings(data: SettingsUpdate, db=Depends(get_db), _admin=Depends(_require_admin)):
    """更新系统配置（仅管理员）"""
    from app.core.config import settings

    for item in data.settings:
        # 白名单校验：仅允许更新业务配置，防止覆盖 SECRET_KEY 等系统级配置
        if item.setting_key not in ALLOWED_SETTING_KEYS:
            raise HTTPException(
                status_code=400,
                detail=f"不允许修改的系统配置项: {item.setting_key}"
            )
        # Check if exists
        query = system_settings_table.select().where(system_settings_table.c.setting_key == item.setting_key)
        existing = await db.fetch_one(query)
        if existing:
            update_query = system_settings_table.update().where(
                system_settings_table.c.setting_key == item.setting_key
            ).values(
                setting_value=item.setting_value,
                description=item.description,
                updated_at=sa.func.now()
            )
            await db.execute(update_query)
        else:
            insert_query = system_settings_table.insert().values(
                setting_key=item.setting_key,
                setting_value=item.setting_value,
                description=item.description
            )
            await db.execute(insert_query)

        # 同步到运行时 settings 对象
        # 空值不同步：保留 .env 或上次的有效值兜底，避免管理员清空后 AI 立刻崩溃
        # 与 main.py lifespan 的空值过滤逻辑保持一致
        if hasattr(settings, item.setting_key) and item.setting_value:
            setattr(settings, item.setting_key, item.setting_value)

    return {"message": "Settings updated successfully"}

@router.delete("/{setting_key}")
async def delete_setting(setting_key: str, db=Depends(get_db), _admin=Depends(_require_admin)):
    """删除系统配置（仅管理员）"""
    if setting_key not in ALLOWED_SETTING_KEYS:
        raise HTTPException(
            status_code=400,
            detail=f"不允许删除的系统配置项: {setting_key}"
        )
    
    query = system_settings_table.delete().where(
        system_settings_table.c.setting_key == setting_key
    )
    await db.execute(query)
    
    # 同步清空运行时 settings 对象
    from app.core.config import settings
    if hasattr(settings, setting_key):
        setattr(settings, setting_key, "")

    return {"message": f"Setting {setting_key} deleted successfully"}

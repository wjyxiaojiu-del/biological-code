"""Horticultural research tools for vegetables, fruits, and flowers."""

from __future__ import annotations

from biological_code.tools.registry import hort_tool

# ─── Crop Info Database ───────────────────────────────────────────────────────

_CROP_DB: dict[str, dict] = {
    "tomato": {
        "name_cn": "番茄",
        "species": "Solanum lycopersicum",
        "family": "Solanaceae",
        "growth_temp": "20-28°C",
        "soil_ph": "6.0-6.8",
        "diseases": ["晚疫病", "早疫病", "灰霉病", "青枯病"],
        "period": "60-80天（定植到收获）",
    },
    "cabbage": {
        "name_cn": "白菜",
        "species": "Brassica rapa subsp. pekinensis",
        "family": "Brassicaceae",
        "growth_temp": "13-20°C",
        "soil_ph": "6.0-7.0",
        "diseases": ["霜霉病", "软腐病", "黑斑病"],
        "period": "45-70天",
    },
    "cucumber": {
        "name_cn": "黄瓜",
        "species": "Cucumis sativus",
        "family": "Cucurbitaceae",
        "growth_temp": "22-30°C",
        "soil_ph": "5.5-7.0",
        "diseases": ["白粉病", "霜霉病", "枯萎病", "角斑病"],
        "period": "40-60天",
    },
    "pepper": {
        "name_cn": "辣椒",
        "species": "Capsicum annuum",
        "family": "Solanaceae",
        "growth_temp": "20-30°C",
        "soil_ph": "5.5-6.8",
        "diseases": ["炭疽病", "疫病", "病毒病"],
        "period": "60-90天",
    },
    "strawberry": {
        "name_cn": "草莓",
        "species": "Fragaria x ananassa",
        "family": "Rosaceae",
        "growth_temp": "15-25°C",
        "soil_ph": "5.5-6.5",
        "diseases": ["白粉病", "灰霉病", "红蜘蛛", "炭疽病"],
        "period": "60-90天（开花到收获）",
    },
    "rose": {
        "name_cn": "玫瑰",
        "species": "Rosa hybrida",
        "family": "Rosaceae",
        "growth_temp": "15-25°C",
        "soil_ph": "6.0-6.8",
        "diseases": ["黑斑病", "白粉病", "蚜虫"],
        "period": "多年生，花期5-11月",
    },
    "chrysanthemum": {
        "name_cn": "菊花",
        "species": "Chrysanthemum morifolium",
        "family": "Asteraceae",
        "growth_temp": "18-25°C",
        "soil_ph": "5.8-6.5",
        "diseases": ["锈病", "白粉病", "蚜虫", "叶斑病"],
        "period": "90-120天",
    },
    "grape": {
        "name_cn": "葡萄",
        "species": "Vitis vinifera",
        "family": "Vitaceae",
        "growth_temp": "20-30°C",
        "soil_ph": "6.0-7.0",
        "diseases": ["霜霉病", "白粉病", "灰霉病"],
        "period": "多年生，果实生长期90-120天",
    },
    "citrus": {
        "name_cn": "柑橘",
        "species": "Citrus reticulata",
        "family": "Rutaceae",
        "growth_temp": "23-32°C",
        "soil_ph": "5.5-6.5",
        "diseases": ["黄龙病", "溃疡病", "疮痂病"],
        "period": "多年生，果实成熟期6-8个月",
    },
    "watermelon": {
        "name_cn": "西瓜",
        "species": "Citrullus lanatus",
        "family": "Cucurbitaceae",
        "growth_temp": "25-35°C",
        "soil_ph": "5.5-6.5",
        "diseases": ["枯萎病", "炭疽病", "蔓枯病"],
        "period": "75-100天",
    },
}


def _find_crop(query: str) -> tuple[str, dict] | None:
    """Fuzzy match crop name. Returns (key, info) or None."""
    query = query.strip()
    for key, info in _CROP_DB.items():
        if query in key or key in query or query in info["name_cn"] or info["name_cn"] in query:
            return key, info
    return None


def _format_crop_info(name: str, info: dict) -> str:
    """Format crop info as a readable string."""
    disease_str = ", ".join(info["diseases"])
    return (
        f"作物: {info['name_cn']}\n"
        f"学名: {info['species']}\n"
        f"科: {info['family']}\n"
        f"适宜温度: {info['growth_temp']}\n"
        f"土壤pH: {info['soil_ph']}\n"
        f"常见病害: {disease_str}\n"
        f"生长周期: {info['period']}"
    )


# ── Tools ────────────────────────────────────────────────────────────────────


@hort_tool(
    name="search_crop_info",
    description="查询蔬菜/水果/花卉作物的基本信息，包括物种、生长条件、常见病害",
    category="horticulture",
)
def search_crop_info(crop_name: str) -> str:
    """Search crop database for horticultural information.

    Args:
        crop_name: Name of the crop (e.g. '番茄', '白菜', '草莓', '玫瑰')
    """
    result = _find_crop(crop_name)
    if result:
        return _format_crop_info(*result)
    available = "、".join(info["name_cn"] for info in _CROP_DB.values())
    return f"未找到作物'{crop_name}'的信息。当前数据库支持: {available}"


@hort_tool(
    name="compare_cultivars",
    description="比较两个蔬菜/水果品种的基本特性（温度、pH、病害、周期）",
    category="horticulture",
)
def compare_cultivars(crop_a: str, crop_b: str) -> str:
    """Compare two crops side by side.

    Args:
        crop_a: First crop name
        crop_b: Second crop name
    """
    res_a = _find_crop(crop_a)
    res_b = _find_crop(crop_b)

    if not res_a:
        return f"未找到作物'{crop_a}'的信息。"
    if not res_b:
        return f"未找到作物'{crop_b}'的信息。"

    key_a, info_a = res_a
    key_b, info_b = res_b

    sep = "-" * 54
    lines = [
        f"{'项目':<10} {info_a['name_cn']:<18} {info_b['name_cn']:<18}",
        sep,
        f"{'学名':<10} {info_a['species']:<18} {info_b['species']:<18}",
        f"{'科':<10} {info_a['family']:<18} {info_b['family']:<18}",
        f"{'温度':<10} {info_a['growth_temp']:<18} {info_b['growth_temp']:<18}",
        f"{'pH':<10} {info_a['soil_ph']:<18} {info_b['soil_ph']:<18}",
        f"{'周期':<10} {info_a['period']:<18} {info_b['period']:<18}",
        "",
        f"{info_a['name_cn']} 病害: {', '.join(info_a['diseases'])}",
        f"{info_b['name_cn']} 病害: {', '.join(info_b['diseases'])}",
    ]
    return "\n".join(lines)


@hort_tool(
    name="search_crop_disease",
    description="查询某作物常见病害及其防治方法",
    category="horticulture",
)
def search_crop_disease(crop_name: str, disease_name: str = "") -> str:
    """Search common diseases for a crop.

    Args:
        crop_name: Crop name
        disease_name: Optional: specific disease to look up
    """
    result = _find_crop(crop_name)
    if not result:
        return f"未找到作物'{crop_name}'的信息。"

    key, info = result
    diseases = info["diseases"]
    cn = info["name_cn"]

    if disease_name:
        disease_name = disease_name.strip()
        matched = [d for d in diseases if disease_name in d]
        if matched:
            d = matched[0]
            return (
                f"作物: {cn}\n"
                f"病害: {d}\n"
                f"建议: 请参考当地植保站推荐药剂，注意轮换用药，避免产生抗药性。"
            )
        return f"未找到病害'{disease_name}'。{cn}的已知病害: {', '.join(diseases)}"

    return f"{cn}常见病害: {', '.join(diseases)}。建议定期巡查，发现病株及时处理。"


@hort_tool(
    name="list_supported_crops",
    description="列出所有当前支持的园艺作物",
    category="horticulture",
)
def list_supported_crops() -> str:
    """List all crops in the database."""
    lines = ["当前支持的园艺作物:"]
    for key, info in _CROP_DB.items():
        lines.append(f"{info['name_cn']} ({info['family']})")
        lines.append(f"  病害: {', '.join(info['diseases'][:3])}")
    return "\n".join(lines)

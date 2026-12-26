"""用真实英雄声明与接口反例验证独立插件，无需安装游戏。"""

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lol_event_enhancement.event_plugin import EventPlugin, load_optional, load_revision
from lol_event_enhancement.event_plugin_build import build_data
from lol_event_enhancement.event_plugin_report import report_plugin


@pytest.fixture(scope="module")
def data() -> bytes:
    """用仓库参考构建一次，避免把一份生成包固定成真值。"""
    return build_data(Path(__file__).resolve().parents[1])


@pytest.fixture(scope="module")
def plugin(data: bytes) -> EventPlugin:
    """模拟宿主在同一批声明上复用读取器。"""
    return EventPlugin(data)


def event(actor: str, name: str) -> dict[str, object]:
    """只提供宿主核实过的英雄范围和原串。"""
    return {"scope": {"kind": "champion", "alias": actor}, "raw_event_name": name}


@pytest.mark.parametrize(
    ("actor", "name", "slot"),
    [
        ("Annie", "Play_vo_AnnieQ_cast3D", "Q"),
        ("Olaf", "Play_vo_Olaf_OlafRecklessStrike_cast3D", "E"),
        ("Graves", "Play_vo_Graves_GravesMove_cast3D", "E"),
        ("Rell", "Play_vo_Rell_RellW_Dismount_cast3D", "W"),
        ("Fizz", "Play_sfx_Fizz_FizzPiercingStrike_OnCast", "Q"),
    ],
)
def test_whole_spell_id(plugin: EventPlugin, actor: str, name: str, slot: str) -> None:
    """按英雄参考和菲兹的受限旧名核对技能，不能按字母或分隔符猜测。"""
    row = plugin.describe(event(actor, name))
    assert row is not None and row["raw_event_name"] == name
    assert row["slot"] == slot and row["parts"] == [slot, "施放"]


def test_attack_and_skin_are_independent(plugin: EventPlugin) -> None:
    """安妮的攻击变体和皮肤编号各自保留，技能与攻击的施放用词分开。"""
    row = plugin.describe(event("Annie", "Play_sfx_AnnieSkin08_AnnieBasicAttack2_OnCast"))
    assert row is not None and row["skin_token"] == "Skin08" and row["variant"] == "2"
    assert row["parts"] == ["普攻2", "出手"]
    hit = plugin.describe(event("Annie", "Play_sfx_Annie_AnnieBasicAttack2_OnHit"))
    assert hit is not None and hit["parts"] == ["普攻2", "命中"]


def test_side_and_target_are_different_roles(plugin: EventPlugin) -> None:
    """璐璐的条件不带人名，厄加特的初遇不带阵营。"""
    for suffix, label in (("Ally", "友方"), ("Enemy", "敌方")):
        row = plugin.describe(event("Lulu", "Play_vo_Lulu_LuluW_cast3D" + suffix))
        assert row is not None and row["side"] == suffix.lower() and "target" not in row
        assert row["parts"] == ["W", "施放", label]
    target = plugin.describe(event("Urgot", "Play_vo_UrgotSkin41_FirstEncounter3DAhri"))
    assert target is not None and target["target"] == {"kind": "champion", "alias": "Ahri"}
    assert target["parts"] == ["初遇", "阿狸"] and "side" not in target


@pytest.mark.parametrize(
    ("actor", "name", "phase", "parts"),
    [
        ("Annie", "Play_sfx_Annie_AnnieE_OnBuffActivate", "buff_activate", ["E", "效果激活"]),
        ("Annie", "Play_sfx_Annie_AnnieE_OnBuffDeactivate", "buff_deactivate", ["E", "效果结束"]),
        ("Caitlyn", "Play_sfx_Caitlyn_CaitlynBasicAttack_OnMissileCast", "missile_cast", ["普攻", "飞弹施放"]),
        ("Caitlyn", "Play_sfx_Caitlyn_CaitlynBasicAttack_OnMissileLaunch", "missile_launch", ["普攻", "弹道发射"]),
        ("Akshan", "Play_sfx_Akshan_AkshanQ_hit_champ", "hit", ["Q", "命中", "英雄"]),
        ("Akshan", "Play_sfx_Akshan_AkshanQ_hit_minion", "hit", ["Q", "命中", "小兵"]),
        ("Rell", "Play_sfx_Rell_RellW_Dismount_land", "land", ["W", "落地"]),
        ("Urgot", "Play_vo_Urgot_UrgotR_cast2D", "cast", ["R", "施放", "2D"]),
        ("Urgot", "Play_vo_Urgot_UrgotR_cast3D", "cast", ["R", "施放"]),
    ],
)
def test_complete_phases(plugin: EventPlugin, actor: str, name: str, phase: str, parts: list[str]) -> None:
    """核对同名技能或攻击下并存的阶段、对象条件和维度标记。"""
    row = plugin.describe(event(actor, name))
    assert row is not None and row["phase"] == phase and row["parts"] == parts


def test_sound_segment_and_lifecycle(plugin: EventPlugin) -> None:
    """两种舞蹈音效写法都标明循环段和开始，不能解释成技能效果激活。"""
    for actor, tail in (("Aatrox", "loop_buffactivate"), ("Ambessa", "buffactivate_loop")):
        row = plugin.describe(event(actor, f"Play_sfx_{actor}_Dance3D_{tail}"))
        assert row is not None and row["phase"] == "audio_start" and row["segment"] == "loop"
        assert row["parts"] == ["舞蹈", "循环", "开始"] and "slot" not in row


def test_spell_component_keeps_variant_and_conflict(data: bytes, plugin: EventPlugin) -> None:
    """攻击编号不等于技能段数，整词的独立反证应阻止按组件重解。"""
    request = event("Nilah", "Play_sfx_Nilah_NilahQAttack2_OnHit")
    row = plugin.describe(request)
    assert row is not None and row["slot"] == "Q" and row["component"] == "attack" and row["variant"] == "2"
    assert row["parts"] == ["Q", "攻击2", "命中"]
    spell = plugin.describe(event("Akshan", "Play_sfx_Akshan_AkshanE3_OnCast"))
    assert spell is not None and spell["slot"] == "E" and spell["spell_variant"] == "3"
    assert spell["parts"] == ["E3", "施放"] and "variant" not in spell
    doc = json.loads(data)
    for conflict in (None, "W"):
        doc["spells"]["Nilah"]["NilahQAttack2"] = conflict
        assert EventPlugin(json.dumps(doc).encode()).describe(request) is None


def test_spell_numbers_stay_with_the_component_or_phase(plugin: EventPlugin) -> None:
    """飞弹和命中各自带编号，左右飞弹不能同名，卡莎的专用组合不能用于别的英雄。"""
    for side, label in (("Left", "左侧"), ("Right", "右侧")):
        name = f"Play_sfx_KaisaSkin01_KaisaQ{side}Missile6_OnHit"
        row = plugin.describe(event("Kaisa", name))
        assert row is not None and row["parts"] == ["Q", label + "飞弹6", "命中"]
        assert row["variant"] == "6" and "spell_variant" not in row
        assert plugin.describe(event("Neeko", name.replace("Kaisa", "Neeko"))) is None
    hit = plugin.describe(event("Neeko", "Play_sfx_NeekoSkin01_NeekoQ_hit3"))
    assert hit is not None and hit["phase_variant"] == "3" and hit["parts"] == ["Q", "命中3"]
    assert "spell_variant" not in hit and "variant" not in hit


def test_attack_conditions_are_complete(plugin: EventPlugin) -> None:
    """阿卡丽的被动普攻要保留近战与小兵条件，不能只读其中一个或直接归入 P。"""
    name = "Play_sfx_AkaliSkin02_AkaliBasicAttackPassiveMeleeMinion_OnHit"
    hit = plugin.describe(event("Akali", name))
    assert hit is not None and hit["action"] == "basic_attack" and "slot" not in hit
    assert hit["parts"] == ["普攻", "命中", "被动近战（小兵）"]
    assert plugin.describe(event("Akali", name.replace("Minion", "Unknown"))) is None


def test_hero_component_scope_and_phase(plugin: EventPlugin) -> None:
    """Akali.yaml 的两条 E 组件各有完整 SFX 证据，Caitlyn 的禁锢规则仅限经典模式。"""
    missile = plugin.describe(event("Akali", "Play_sfx_Akali_AkaliEmis_OnMissileLaunch"))
    attack = plugin.describe(event("Akali", "Play_sfx_Akali_AkaliEbattack_hit"))
    assert missile is not None and missile["component"] == "shuriken_flip_missile"
    assert missile["parts"] == ["E", "隼舞手里剑", "弹道发射"]
    assert attack is not None and attack["component"] == "shuriken_flip_followup"
    assert attack["parts"] == ["E", "隼舞二段攻击", "命中"]
    assert plugin.describe(event("Akali", "Play_vo_Akali_AkaliEbattack_hit")) is None
    assert plugin.describe(event("Caitlyn", "Play_sfx_Caitlyn_CaitlynWSnare_OnBuffActivate")) is None


def test_hero_component_conflict(data: bytes) -> None:
    """完整 ID 的相反证据需撤下本条解释，不能用专属词条覆盖，其他组件仍可使用。"""
    doc = json.loads(data)
    doc["spells"]["Akali"]["AkaliEmis"] = "W"
    plugin = EventPlugin(json.dumps(doc).encode())
    assert plugin.describe(event("Akali", "Play_sfx_Akali_AkaliEmis_OnMissileLaunch")) is None
    assert plugin.describe(event("Akali", "Play_sfx_Akali_AkaliEbattack_hit")) is not None


def test_interaction_roles(plugin: EventPlugin) -> None:
    """分别保留语音中的群体、英雄、技能和配合该技能的对象。"""
    group = plugin.describe(event("Irelia", "Play_vo_Irelia_FirstEncounter3DNoxus"))
    assert group is not None and group["target"] == {"kind": "group", "alias": "Noxus"}
    assert group["parts"] == ["初遇", "诺克萨斯"]
    kill = plugin.describe(event("Hwei", "Play_vo_Hwei_Kill3DAhri"))
    assert kill is not None and kill["parts"] == ["击杀", "阿狸"] and "side" not in kill
    recast = plugin.describe(event("Urgot", "Play_vo_Urgot_UrgotRRecastMissile_cast3DAmumu"))
    assert recast is not None and recast["target"] == {"kind": "champion", "alias": "Amumu"}
    assert recast["slot"] == "R" and recast["component"] == "recast_missile" and recast["phase"] == "cast"


def test_dialogue_keeps_partner_and_both_numbers(plugin: EventPlugin) -> None:
    """对话编号、动作编号和尾部变体分别来自原串，搭档也必须与主体匹配。"""
    far = plugin.describe(event("Xayah", "Play_vo_Xayah_Chat3DRakanFar_Move2DStandard05_Chat4"))
    assert far is not None and far["parts"] == ["对话4", "洛（远处）", "常规移动05"]
    name = "Play_vo_Xayah_Chat3DRakanNear_Taunt3DGeneral01_Chat2_01"
    near = plugin.describe(event("Xayah", name))
    assert near is not None and near["dialogue"] == {
        "partner": "Rakan",
        "distance": "near",
        "cue": "Taunt3DGeneral",
        "cue_id": "01",
        "chat_id": "2",
        "take": "01",
    }
    assert near["parts"] == ["对话2", "洛（近处）", "通用嘲讽01", "变体01"]
    assert plugin.describe(event("Xayah", name.replace("Rakan", "Ezreal"))) is None
    assert plugin.describe(event("Xayah", name + "_02")) is None


@pytest.mark.parametrize(
    ("actor", "name"),
    [
        ("Naafiri", "Play_vo_Naafiri_NaafiriR_cast3D"),
        ("Graves", "Play_vo_Graves_Move2DStandard"),
        ("Annie", "Play_sfx_AnnieTibbers_AnnieTibbersBasicAttack2_OnHit"),
        ("Annie", "Stop_sfx_Annie_AnnieQ_OnMissileLaunch"),
        ("Lulu", "Play_vo_AnnieQ_cast3D"),
        ("Urgot", "Play_sfx_UrgotSkin41_R_GrindersOut"),
        ("Lulu", "Play_vo_Lulu_LuluW_cast3DEnemyExtra"),
        ("Urgot", "Play_vo_UrgotSkin41_FirstEncounter3DAhriSkin01"),
        ("Annie", "Stop_sfx_Annie_AnnieE_OnBuffActivate"),
        ("Naafiri", "Play_sfx_Naafiri_NaafiriR_OnBuffDeactivate"),
        ("Naafiri", "Play_sfx_Naafiri_NaafiriWMissile_OnHit"),
        ("Naafiri", "Play_sfx_Naafiri_NaafiriR2_OnCast"),
        ("Akshan", "Play_sfx_Akshan_AkshanQ_hit_minion_extra"),
        ("Annie", "Play_vo_Annie_AnnieRRecastMissile_cast3DAmumu"),
        ("Zoe", "Play_vo_Zoe_Move2DFirstEnemy"),
        ("Zoe", "Play_vo_Zoe_Move2DFirstEnemyEzrealLux"),
        ("Aatrox", "Play_sfx_Aatrox_Dance3D_loop_music"),
        ("Irelia", "Play_vo_Irelia_Attack2DSentinel"),
    ],
)
def test_no_partial_label(plugin: EventPlugin, actor: str, name: str) -> None:
    """冲突、错主体、非播放动作及未解释的尾部不能产生半条说明。"""
    assert plugin.describe(event(actor, name)) is None


def test_no_letter_fallback_or_first_match(data: bytes) -> None:
    """拿掉证据或引入相反的完整解释时，两种读法都不能抢先返回。"""
    doc = json.loads(data)
    del doc["spells"]["Annie"]["AnnieQ"]
    doc["spells"]["Annie"]["AnnieBasicAttack"] = "Q"
    reader = EventPlugin(json.dumps(doc).encode())
    assert reader.describe(event("Annie", "Play_vo_AnnieQ_cast3D")) is None
    assert reader.describe(event("Annie", "Play_sfx_Annie_AnnieBasicAttack_OnCast")) is None


def test_optional_package_failure(data: bytes, tmp_path: Path) -> None:
    """损坏、重复映射和不兼容时整包停用，已有读者仍能完成当前批次。"""
    path = tmp_path / "zh_CN.json"
    path.write_bytes(data)
    valid = load_optional(path)
    assert valid is not None
    for invalid in (
        data[:32],
        b'{"locale":"zh_CN",' + data[1:],
        json.dumps({**json.loads(data), "format": "unknown"}).encode(),
    ):
        path.write_bytes(invalid)
        errors: list[str] = []
        assert load_optional(path, on_error=errors.append) is None and len(errors) == 1
    assert valid.describe(event("Annie", "Play_vo_AnnieQ_cast3D")) is not None
    assert load_optional(None) is None


def test_revision_fallback(data: bytes, plugin: EventPlugin, tmp_path: Path) -> None:
    """两个单独可读的包错配时保留旧实例。明确关闭或新版未命中时不能取旧解释。"""
    source = event("Akali", "Play_sfx_Akali_AkaliEmis_OnMissileLaunch")
    assert plugin.describe(source) is not None
    candidate = json.loads(data)
    del candidate["spell_components"]["sfx"]["Akali"]
    payload = json.dumps(candidate).encode()
    path = tmp_path / "zh_CN.json"
    manifest = path.with_suffix(".manifest.json")
    path.write_bytes(payload)
    manifest.write_text(json.dumps(plugin.manifest()), encoding="utf-8")
    assert load_revision(path, previous=plugin) is plugin
    assert load_revision(path) is None
    manifest.write_text(json.dumps(EventPlugin(payload).manifest()), encoding="utf-8")
    updated = load_revision(path, previous=plugin)
    assert updated is not None and updated.revision != plugin.revision
    assert updated.describe(source) is None
    assert load_revision(None, previous=plugin) is None


def test_jsonl_preserves_rows(data: bytes, tmp_path: Path) -> None:
    """同名声明与错误输入逐行占位，跨进程运行只需标准库和一份数据。"""
    path = tmp_path / "zh_CN.json"
    path.write_bytes(data)
    reader = Path(__file__).resolve().parents[1] / "src" / "lol_event_enhancement" / "event_plugin.py"
    name = "Play_vo_Zoe_Move2DFirstEnemyEzreal"
    zoe = json.dumps(event("Zoe", name))
    lines = [zoe, "{", zoe[:-1] + ', "extra": NaN}', json.dumps(event("Lulu", name)), zoe]
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(reader), "--data", str(path), "--jsonl"],
        input="\n".join(lines).encode(),
        cwd=tmp_path,
        capture_output=True,
    )
    assert result.returncode != 0
    first, broken, nonfinite, wrong_scope, repeated = map(json.loads, result.stdout.splitlines())
    assert broken is None and nonfinite is None and wrong_scope is None and first == repeated
    assert first["raw_event_name"] == name and first["side"] == "enemy"
    assert first["target"] == {"kind": "champion", "alias": "Ezreal"}
    assert first["parts"] == ["首次移动", "敌方", "伊泽瑞尔"]


def test_report_counts_only_distinguishable_media_rows(data: bytes, tmp_path: Path) -> None:
    """蝎子的两条死亡仍同名。重复激活和无媒体的结束不能让唯一的结束行错计。"""
    source = tmp_path / "source.csv"
    package = tmp_path / "zh_CN.json"
    package.write_bytes(data)
    activate = "Play_sfx_Annie_AnnieE_OnBuffActivate"
    deactivate = "Play_sfx_Annie_AnnieE_OnBuffDeactivate"
    rows = [
        ("Skarner", "死亡", "Play_vo_Skarner_Death3D", 1),
        ("Skarner", "死亡", "Play_vo_Skarner_Death5D", 1),
        ("Annie", "E", activate, 1),
        ("Annie", "E", activate, 1),
        ("Annie", "E", deactivate, 1),
        ("Annie", "E", deactivate, 0),
    ]
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "内部名",
                "基础分类",
                "事件原名",
                "关联位置数",
                "原始分类",
                "事件哈希",
                "声明皮肤序号",
                "媒体类型",
                "基础说明",
                "已有对象",
            ]
        )
        hashes: dict[str, int] = {}
        for actor, action, name, linked in rows:
            media = "VO" if actor == "Skarner" else "SFX"
            writer.writerow(
                [actor, action, name, linked, "base", hashes.setdefault(name, len(hashes)), "0", media, "", ""]
            )
    report = tmp_path / "report"
    counts = report_plugin(package, [source], report)["sources"][0]["media"]
    assert counts["linked_rows"] == 5 and counts["matches_base_label"] == 1 and counts["newly_distinct"] == 1
    with (report / source.name).open(encoding="utf-8-sig", newline="") as stream:
        result = list(csv.DictReader(stream))
    assert [r["事件原名"] for r in result] == [r[2] for r in rows]
    assert [r["区分效果"] for r in result] == ["与基础相同", "", "仍同名", "仍同名", "新分开", ""]

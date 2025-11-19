import discord
from discord.ext import commands, tasks
from discord import app_commands
import os
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID"))

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

SETTINGS_FILE = "settings.json"

# -----------------------
# 設定の読み書き
# -----------------------

default_settings = {
    "mode": "all",
    "target_channel": None,
    "excluded_channels": [],
    "kick_action": "kick",
    "timeout_minutes": 10,
    "target_time": "02:00"
}

def load_settings():
    if not os.path.exists(SETTINGS_FILE):
        save_settings(default_settings)
    with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_settings(data):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

settings = load_settings()


# -----------------------
# Bot準備
# -----------------------

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"Slash commands synced: {len(synced)}")
    except Exception as e:
        print(e)

    check_vc_time.start()


# -----------------------
# Slash commands
# -----------------------

@bot.tree.command(name="vc-mode", description="VC対象モードを設定（all/single/except）")
async def vc_mode(interaction: discord.Interaction, mode: str):
    if mode not in ["all", "single", "except"]:
        return await interaction.response.send_message("all / single / except のみ選べます", ephemeral=True)

    settings["mode"] = mode
    save_settings(settings)
    await interaction.response.send_message(f"モードを `{mode}` に変更しました。")


@bot.tree.command(name="vc-set-channel", description="singleモード時の対象VCを設定")
async def vc_set_channel(interaction: discord.Interaction, channel: discord.VoiceChannel):
    settings["target_channel"] = channel.id
    save_settings(settings)
    await interaction.response.send_message(f"対象VCを `{channel.name}` に設定しました。")


@bot.tree.command(name="vc-exclude", description="除外VCを追加または削除")
async def vc_exclude(interaction: discord.Interaction, action: str, channel: discord.VoiceChannel):
    if action == "add":
        if channel.id not in settings["excluded_channels"]:
            settings["excluded_channels"].append(channel.id)
            save_settings(settings)
        msg = f"`{channel.name}` を除外に追加しました。"
    elif action == "remove":
        if channel.id in settings["excluded_channels"]:
            settings["excluded_channels"].remove(channel.id)
            save_settings(settings)
        msg = f"`{channel.name}` を除外から削除しました。"
    else:
        msg = "action は add / remove のみです。"

    await interaction.response.send_message(msg)


@bot.tree.command(name="vc-action", description="蹴るかタイムアウトするか設定")
async def vc_action(interaction: discord.Interaction, action: str, timeout_minutes: int = 10):
    if action not in ["kick", "timeout"]:
        return await interaction.response.send_message("kick か timeout を選んでください。", ephemeral=True)

    settings["kick_action"] = action
    settings["timeout_minutes"] = timeout_minutes
    save_settings(settings)

    await interaction.response.send_message(f"行動を `{action}` に設定しました。")


@bot.tree.command(name="vc-time", description="実行時刻を設定（例: 02:00）")
async def vc_time(interaction: discord.Interaction, time: str):
    settings["target_time"] = time
    save_settings(settings)
    await interaction.response.send_message(f"時刻を `{time}` に設定しました。")


@bot.tree.command(name="vc-status", description="現在の設定を表示")
async def vc_status(interaction: discord.Interaction):
    msg = (
        f"**VC掃除設定**\n"
        f"- モード: {settings['mode']}\n"
        f"- 対象VC(single時): {settings['target_channel']}\n"
        f"- 除外VC: {settings['excluded_channels']}\n"
        f"- 行動: {settings['kick_action']}\n"
        f"- timeout分: {settings['timeout_minutes']}\n"
        f"- 実行時刻: {settings['target_time']}\n"
    )
    await interaction.response.send_message(msg)


# -----------------------
# 定期処理（毎分チェック）
# -----------------------

@tasks.loop(minutes=1)
async def check_vc_time():
    now = datetime.now().strftime("%H:%M")
    if now != settings["target_time"]:
        return

    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        return

    # 対象VC一覧
    if settings["mode"] == "all":
        target_vcs = guild.voice_channels

    elif settings["mode"] == "single":
        vc = guild.get_channel(settings["target_channel"])
        target_vcs = [vc] if vc else []

    elif settings["mode"] == "except":
        target_vcs = [vc for vc in guild.voice_channels if vc.id not in settings["excluded_channels"]]

    # メンバー処理
    for vc in target_vcs:
        for member in vc.members:
            try:
                if settings["kick_action"] == "kick":
                    await member.move_to(None)
                elif settings["kick_action"] == "timeout":
                    until = datetime.utcnow() + timedelta(minutes=settings["timeout_minutes"])
                    await member.timeout(until, reason="夜更かし防止")
            except Exception as e:
                print(f"Error with {member}: {e}")


# -----------------------
# Bot起動
# -----------------------

bot.run(TOKEN)

import os
import json
import discord
from discord.ext import tasks, commands
from discord import app_commands
from datetime import datetime, timedelta

TOKEN = os.getenv("DISCORD_TOKEN")
TARGET_CHANNEL_ID = int(os.getenv("TARGET_CHANNEL_ID"))

CONFIG_FILE = "config.json"

# --------------------------------------------------
# 設定ファイルの読み込み / 保存
# --------------------------------------------------
def load_config():
    if not os.path.exists(CONFIG_FILE):
        default = {
            "mode": "disconnect",     # or "timeout"
            "timeout_seconds": 300,
            "hour": 2,
            "minute": 0
        }
        save_config(default)
        return default
    with open(CONFIG_FILE, "r") as f:
        return json.load(f)

def save_config(data):
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)

config = load_config()

# --------------------------------------------------
# Bot 本体
# --------------------------------------------------
intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Logged in as {bot.user}")
    check_task.start()

# --------------------------------------------------
# Slash Commands
# --------------------------------------------------

# /setmode
@bot.tree.command(name="setmode", description="キック方法を設定（disconnect / timeout）")
@app_commands.describe(
    mode="disconnect = VC切断 / timeout = 一定時間ミュート",
    timeout_seconds="timeoutモードの場合の秒数（任意）"
)
async def setmode(interaction: discord.Interaction, mode: str, timeout_seconds: int = 300):
    mode = mode.lower()
    if mode not in ["disconnect", "timeout"]:
        await interaction.response.send_message("mode は 'disconnect' か 'timeout' を指定してください。", ephemeral=True)
        return

    config["mode"] = mode
    config["timeout_seconds"] = timeout_seconds
    save_config(config)

    await interaction.response.send_message(
        f"モードを **{mode}** に設定しました。\n"
        f"タイムアウト秒数: {timeout_seconds}s"
    )

# /settime
@bot.tree.command(name="settime", description="キック時刻を設定")
async def settime(interaction: discord.Interaction, hour: int, minute: int):
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        await interaction.response.send_message("正しい時刻を指定してください。", ephemeral=True)
        return

    config["hour"] = hour
    config["minute"] = minute
    save_config(config)

    await interaction.response.send_message(
        f"キック時刻を **{hour:02d}:{minute:02d}** に設定しました。"
    )

# /status
@bot.tree.command(name="status", description="現在の設定を表示")
async def status(interaction: discord.Interaction):
    msg = (
        f"📌 **現在の設定**\n"
        f"- モード: **{config['mode']}**\n"
        f"- タイムアウト秒数: **{config['timeout_seconds']} 秒**\n"
        f"- キック時刻: **{config['hour']:02d}:{config['minute']:02d}**\n"
    )
    await interaction.response.send_message(msg)

# --------------------------------------------------
# 自動チェックタスク
# --------------------------------------------------
@tasks.loop(minutes=1)
async def check_task():
    now = datetime.now().time()
    if now.hour == config["hour"] and now.minute == config["minute"]:
        channel = bot.get_channel(TARGET_CHANNEL_ID)

        if not isinstance(channel, discord.VoiceChannel):
            print("VCが見つからない")
            return

        # VC内メンバーに対して処理
        for member in channel.members:
            if config["mode"] == "disconnect":
                await member.move_to(None)

            elif config["mode"] == "timeout":
                expire = discord.utils.utcnow() + timedelta(seconds=config["timeout_seconds"])
                try:
                    await member.edit(timed_out_until=expire)
                except:
                    pass

        print("処理完了")

bot.run(TOKEN)

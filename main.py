import discord
from discord.ext import commands
import yt_dlp
import asyncio
import os
from dotenv import load_dotenv
from collections import deque

# =========================
# ENV
# =========================
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN topilmadi")

# =========================
# BOT CONFIG
# =========================
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# =========================
# HELP
# =========================
HELP_TEXT = """
🎵 **Music Bot**

▶️ `!play <nom yoki link>`
⏸️ `!pause`
▶️ `!resume`
⏭️ `!skip`
⏹️ `!stop`
"""

# =========================
# QUEUE
# =========================
queues = {}

def get_queue(guild_id):
    if guild_id not in queues:
        queues[guild_id] = deque()
    return queues[guild_id]

# =========================
# YTDLP OPUS SOURCE (FINAL)
# =========================
class YTDLPSource(discord.FFmpegOpusAudio):
    @classmethod
    async def from_search(cls, search):
        ydl_opts = {
            "format": "bestaudio",
            "quiet": True,
            "default_search": "ytsearch",
            "noplaylist": True,
        }

        loop = asyncio.get_event_loop()
        data = await loop.run_in_executor(
            None,
            lambda: yt_dlp.YoutubeDL(ydl_opts).extract_info(search, download=False)
        )

        if "entries" in data:
            data = data["entries"][0]

        return cls(
            data["url"],
            before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
        )

# =========================
# EVENTS
# =========================
@bot.event
async def on_ready():
    print(f"✅ {bot.user} ishga tushdi!")

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if not message.content.startswith("!"):
        await message.channel.send(HELP_TEXT)

    await bot.process_commands(message)

# =========================
# PLAYER
# =========================
async def play_next(ctx):
    queue = get_queue(ctx.guild.id)

    if not queue:
        await ctx.voice_client.disconnect()
        return

    search = queue.popleft()
    source = await YTDLPSource.from_search(search)

    ctx.voice_client.play(
        source,
        after=lambda e: asyncio.run_coroutine_threadsafe(
            play_next(ctx), bot.loop
        )
    )

    await ctx.send("🎶 Musiqa ijro etilmoqda")

# =========================
# COMMANDS
# =========================
@bot.command()
async def play(ctx, *, search=None):
    if not search:
        await ctx.send(HELP_TEXT)
        return

    if not ctx.author.voice:
        await ctx.send("❌ Voice kanalga kiring")
        return

    if not ctx.voice_client:
        await ctx.author.voice.channel.connect()

    queue = get_queue(ctx.guild.id)
    queue.append(search)

    if not ctx.voice_client.is_playing():
        await play_next(ctx)

@bot.command()
async def pause(ctx):
    if ctx.voice_client:
        ctx.voice_client.pause()

@bot.command()
async def resume(ctx):
    if ctx.voice_client:
        ctx.voice_client.resume()

@bot.command()
async def skip(ctx):
    if ctx.voice_client:
        ctx.voice_client.stop()

@bot.command()
async def stop(ctx):
    get_queue(ctx.guild.id).clear()
    if ctx.voice_client:
        await ctx.voice_client.disconnect()

# =========================
# RUN
# =========================
bot.run(TOKEN)

import discord
from discord.ext import commands
import yt_dlp as youtube_dl
import asyncio
import os
from dotenv import load_dotenv

# .env faylidan tokenni o'qish
load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')

# Bot sozlamalari
intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix='!', intents=intents)

# YouTube yuklab olish sozlamalari
ytdl_format_options = {
    'format': 'bestaudio/best',
    'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
}

ffmpeg_options = {
    'options': '-vn'
}

ytdl = youtube_dl.YoutubeDL(ytdl_format_options)


class YTDLSource(discord.PCMVolumeTransformer):
    """YouTube audio manbai"""
    
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=False):
        """URL dan audio olish"""
        loop = loop or asyncio.get_event_loop()
        data = await loop.run_in_executor(None, lambda: ytdl.extract_info(url, download=not stream))

        if 'entries' in data:
            data = data['entries'][0]

        filename = data['url'] if stream else ytdl.prepare_filename(data)
        return cls(discord.FFmpegPCMAudio(filename, **ffmpeg_options), data=data)


class MusicBot(commands.Cog):
    """Musiqa bot komandlari"""
    
    def __init__(self, bot):
        self.bot = bot
        self.queue = []  # Musiqa navbati

    @commands.command(name='join', help='Botni ovozli kanalga qo\'shadi')
    async def join(self, ctx):
        """Botni ovozli kanalga ulash"""
        if not ctx.message.author.voice:
            await ctx.send("❌ Siz ovozli kanalda emassiz!")
            return
        
        channel = ctx.message.author.voice.channel
        
        if ctx.voice_client is not None:
            return await ctx.voice_client.move_to(channel)
        
        await channel.connect()
        await ctx.send(f"✅ {channel.name} kanaliga ulandi!")

    @commands.command(name='play', help='Musiqa chalish (!play <URL yoki qidiruv>')
    async def play(self, ctx, *, query):
        """Musiqa chalish"""
        
        # Ovozli kanalga ulash
        if ctx.voice_client is None:
            if ctx.author.voice:
                await ctx.author.voice.channel.connect()
            else:
                await ctx.send("❌ Ovozli kanalga kiring!")
                return
        
        # Yuklanayotganini ko'rsatish
        async with ctx.typing():
            try:
                # Agar URL bo'lmasa, qidirish
                if not query.startswith('http'):
                    query = f"ytsearch:{query}"
                
                player = await YTDLSource.from_url(query, loop=self.bot.loop, stream=True)
                
                # Agar biror musiqa chalinyotgan bo'lsa, navbatga qo'shish
                if ctx.voice_client.is_playing():
                    self.queue.append(player)
                    await ctx.send(f'🎵 Navbatga qo\'shildi: **{player.title}**')
                else:
                    ctx.voice_client.play(player, after=lambda e: self.play_next(ctx))
                    await ctx.send(f'🎶 Ijro etilmoqda: **{player.title}**')
                    
            except Exception as e:
                await ctx.send(f"❌ Xato: {str(e)}")

    def play_next(self, ctx):
        """Keyingi qo'shiqni chalish"""
        if len(self.queue) > 0:
            player = self.queue.pop(0)
            ctx.voice_client.play(player, after=lambda e: self.play_next(ctx))

    @commands.command(name='pause', help='Musiqani pauza qilish')
    async def pause(self, ctx):
        """Musiqani pauza qilish"""
        if ctx.voice_client and ctx.voice_client.is_playing():
            ctx.voice_client.pause()
            await ctx.send("⏸️ Pauza qilindi")
        else:
            await ctx.send("❌ Hozir musiqa ijro etilmayapti")

    @commands.command(name='resume', help='Musiqani davom ettirish')
    async def resume(self, ctx):
        """Musiqani davom ettirish"""
        if ctx.voice_client and ctx.voice_client.is_paused():
            ctx.voice_client.resume()
            await ctx.send("▶️ Davom ettirildi")
        else:
            await ctx.send("❌ Musiqa pauza qilinmagan")

    @commands.command(name='skip', help='Joriy qo\'shiqni o\'tkazib yuborish')
    async def skip(self, ctx):
        """Qo'shiqni o'tkazish"""
        if ctx.voice_client and ctx.voice_client.is_playing():
            ctx.voice_client.stop()
            await ctx.send("⏭️ O'tkazib yuborildi")
        else:
            await ctx.send("❌ Hozir musiqa ijro etilmayapti")

    @commands.command(name='stop', help='Musiqani to\'xtatish va navbatni tozalash')
    async def stop(self, ctx):
        """Musiqani to'xtatish"""
        self.queue.clear()
        if ctx.voice_client and ctx.voice_client.is_playing():
            ctx.voice_client.stop()
            await ctx.send("⏹️ To'xtatildi")
        else:
            await ctx.send("❌ Hozir musiqa ijro etilmayapti")

    @commands.command(name='queue', help='Musiqa navbatini ko\'rish')
    async def show_queue(self, ctx):
        """Navbatni ko'rsatish"""
        if len(self.queue) == 0:
            await ctx.send("📋 Navbat bo'sh")
        else:
            queue_list = "\n".join([f"{i+1}. {player.title}" for i, player in enumerate(self.queue)])
            await ctx.send(f"📋 **Navbat:**\n{queue_list}")

    @commands.command(name='leave', help='Botni ovozli kanaldan chiqarish')
    async def leave(self, ctx):
        """Ovozli kanaldan chiqish"""
        if ctx.voice_client:
            await ctx.voice_client.disconnect()
            await ctx.send("👋 Ovozli kanaldan chiqildi")
        else:
            await ctx.send("❌ Bot ovozli kanalda emas")

    @commands.command(name='volume', help='Ovoz balandligini o\'zgartirish (0-100)')
    async def volume(self, ctx, volume: int):
        """Ovoz balandligini o'zgartirish"""
        if ctx.voice_client is None:
            return await ctx.send("❌ Bot ovozli kanalda emas")
        
        if 0 <= volume <= 100:
            ctx.voice_client.source.volume = volume / 100
            await ctx.send(f"🔊 Ovoz balandligi: {volume}%")
        else:
            await ctx.send("❌ Ovoz balandligi 0-100 oralig'ida bo'lishi kerak")


@bot.event
async def on_ready():
    """Bot tayyor bo'lganda"""
    print(f'✅ {bot.user} sifatida tizimga kirildi!')
    print(f'🤖 Bot ID: {bot.user.id}')
    print('─' * 50)
    
    # Bot statusini o'rnatish
    await bot.change_presence(activity=discord.Game(name="🎵 !help - yordam"))


@bot.event
async def on_command_error(ctx, error):
    """Xatolarni boshqarish"""
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("❌ Noto'g'ri buyruq! `!help` dan foydalaning")
    elif isinstance(error, commands.CommandNotFound):
        await ctx.send("❌ Bunday buyruq topilmadi! `!help` dan foydalaning")
    else:
        await ctx.send(f"❌ Xato: {str(error)}")


# Musiqa botini qo'shish
async def main():
    async with bot:
        await bot.add_cog(MusicBot(bot))
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
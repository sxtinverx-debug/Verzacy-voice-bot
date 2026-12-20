import os
import json
import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import discord
from dotenv import load_dotenv
from discord import app_commands
from discord.ext import tasks

load_dotenv()

# ---------------- ตั้งค่า ----------------
# ใช้ชื่อตัวแปรเดียวกับ Verzacyusers (BOT_TOKEN) ตั้งค่าใน Railway > Variables
TOKEN = os.getenv("BOT_TOKEN")
VOICE_CHANNEL_ID = int(os.getenv("VOICE_CHANNEL_ID", "1570066364595572787"))

TZ = ZoneInfo("Asia/Bangkok")
JOIN_HOUR = 6    # 06:00 เข้าห้อง
LEAVE_HOUR = 0   # 00:00 ออกจากห้อง (เที่ยงคืน)

# ไฟล์เก็บสถานะ เปิด/ปิด ระบบออโต้
# ถ้าใช้ Railway แนะนำให้ผูก Volume แล้วตั้ง STATE_FILE=/data/state.json
STATE_FILE = os.getenv("STATE_FILE", "state.json")

# ---- ระบบ Verify (ปุ่มรับยศ) ----
VERIFY_ROLE_ID = int(os.getenv("VERIFY_ROLE_ID", "1526959285601308762"))
VERIFY_BANNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "verify_identity_banner.gif")
VERIFY_BANNER_NAME = "verify_identity_banner.gif"
VERIFY_BUTTON_ID = "verzacy:verify:get_role"
VERIFY_EMBED_COLOR = 0x2B2D31  # สีเดียวกับกล่อง Ticket
# ---------------------------------------

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("voice-bot")


def load_state() -> bool:
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return bool(json.load(f).get("enabled", False))
    except (FileNotFoundError, json.JSONDecodeError):
        # ไม่มีไฟล์ -> ใช้ค่าเริ่มต้นจาก env (AUTO_ENABLED=true จะเปิดอัตโนมัติหลังรีสตาร์ท)
        return os.getenv("AUTO_ENABLED", "false").lower() == "true"


def save_state(enabled: bool) -> None:
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"enabled": enabled}, f)
    except OSError as e:
        log.warning("บันทึกสถานะไม่ได้: %s", e)


def in_online_window() -> bool:
    """06:00 - 23:59 (เวลาไทย) = ควรอยู่ในห้อง / 00:00 - 05:59 = ควรออก"""
    now = datetime.now(TZ)
    return now.hour >= JOIN_HOUR


# ---------------- ระบบ Verify ----------------
class VerifyButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            style=discord.ButtonStyle.secondary,  # ปุ่มสีเทา
            label="กดปุ่มเพื่อรับยศ",
            custom_id=VERIFY_BUTTON_ID,
        )

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        if guild is None or not isinstance(member, discord.Member):
            return await interaction.response.send_message("ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True)

        role = guild.get_role(VERIFY_ROLE_ID)
        if role is None:
            log.error("ไม่พบยศ ID %s ในเซิร์ฟเวอร์ %s", VERIFY_ROLE_ID, guild.id)
            return await interaction.response.send_message(
                "ไม่พบยศในระบบ กรุณาแจ้งแอดมิน", ephemeral=True
            )

        if role in member.roles:
            return await interaction.response.send_message(
                f"คุณได้รับยศ {role.mention} อยู่แล้ว", ephemeral=True
            )

        try:
            await member.add_roles(role, reason="Verify identity (กดปุ่มรับยศ)")
        except discord.Forbidden:
            log.error("บอทแอดยศไม่ได้: ตรวจสิทธิ์ Manage Roles และลำดับยศของบอทต้องอยู่เหนือยศ %s", role.name)
            return await interaction.response.send_message(
                "บอทไม่มีสิทธิ์แอดยศนี้ กรุณาแจ้งแอดมิน", ephemeral=True
            )
        except discord.HTTPException as e:
            log.exception("แอดยศไม่สำเร็จ: %s", e)
            return await interaction.response.send_message(
                "เกิดข้อผิดพลาด ลองใหม่อีกครั้ง", ephemeral=True
            )

        await interaction.response.send_message(
            f"ยืนยันตัวตนสำเร็จ! คุณได้รับยศ {role.mention} แล้ว", ephemeral=True
        )


class VerifyView(discord.ui.View):
    """ปุ่มรับยศ (persistent: ยังใช้ได้หลังบอทรีสตาร์ท)"""

    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(VerifyButton())


def build_verify_embed() -> discord.Embed:
    """กล่อง Verify แบบ Embed ขนาดเล็ก (สไตล์เดียวกับ Ticket)"""
    embed = discord.Embed(
        description=(
            "# Verzacy Store ㆍ Primever ⭑.ᐟ\n"
            "╰ㆍจำหน่าย Setting & Reshade บริการปรับคอม\n"
            "ㆍจิ้มปุ่มด้านล่างเพื่อรับยศ และ เข้ามาลั่นได้เลย"
        ),
        color=VERIFY_EMBED_COLOR,
    )
    embed.set_image(url=f"attachment://{VERIFY_BANNER_NAME}")
    embed.set_footer(text="Verify identity By Verzacy Store")
    return embed


class VoiceBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()  # รวม voice_states แล้ว
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.enabled = load_state()
        self.lock = asyncio.Lock()

    async def setup_hook(self):
        self.add_view(VerifyView())  # ให้ปุ่ม Verify ทำงานต่อหลังรีสตาร์ท
        await self.tree.sync()
        self.scheduler.start()

    async def on_ready(self):
        log.info("ล็อกอินเป็น %s | auto=%s", self.user, self.enabled)

    # ---------- ฟังก์ชันหลัก ----------
    async def get_voice_channel(self):
        ch = self.get_channel(VOICE_CHANNEL_ID)
        if ch is None:
            try:
                ch = await self.fetch_channel(VOICE_CHANNEL_ID)
            except discord.HTTPException:
                return None
        return ch

    async def join_room(self):
        ch = await self.get_voice_channel()
        if not isinstance(ch, (discord.VoiceChannel, discord.StageChannel)):
            log.error("ไม่พบห้องเสียง ID %s", VOICE_CHANNEL_ID)
            return False

        vc = ch.guild.voice_client
        try:
            if vc and vc.is_connected():
                if vc.channel.id != ch.id:
                    await vc.move_to(ch)
                return True
            if vc:  # สถานะค้าง
                await vc.disconnect(force=True)
            await ch.connect(self_deaf=True, reconnect=True)
            log.info("เข้าห้อง %s แล้ว", ch.name)
            return True
        except Exception as e:
            log.exception("เข้าห้องไม่สำเร็จ: %s", e)
            return False

    async def leave_room(self):
        for vc in list(self.voice_clients):
            try:
                await vc.disconnect(force=True)
                log.info("ออกจากห้องเสียงแล้ว")
            except Exception as e:
                log.exception("ออกจากห้องไม่สำเร็จ: %s", e)

    async def sync_state(self):
        """ทำให้สถานะจริงตรงกับตารางเวลา (เข้า 06:00 / ออก 00:00)"""
        async with self.lock:
            if self.enabled and in_online_window():
                await self.join_room()
            else:
                await self.leave_room()

    # ---------- ตัวตั้งเวลา: เช็คทุก 30 วินาที ----------
    # ทำให้เข้า 06:00 ออก 00:00 ทุกวัน และถ้าบอทหลุด/รีสตาร์ท จะกลับเข้าห้องเองในช่วงเวลา
    @tasks.loop(seconds=30)
    async def scheduler(self):
        await self.sync_state()

    @scheduler.before_loop
    async def before_scheduler(self):
        await self.wait_until_ready()


bot = VoiceBot()


@bot.tree.command(name="launch", description="เปิดระบบเข้า-ออกห้องเสียงอัตโนมัติ (06:00 เข้า / 00:00 ออก)")
@app_commands.default_permissions(administrator=True)
async def launch(interaction: discord.Interaction):
    bot.enabled = True
    save_state(True)
    await interaction.response.defer(ephemeral=True)
    await bot.sync_state()

    if in_online_window():
        msg = "✅ เปิดระบบแล้ว และเข้าห้องเสียงเรียบร้อย\n🕕 จะอยู่ในห้องจนถึง 00:00 แล้วกลับเข้าใหม่ทุกวัน 06:00 (เวลาไทย)"
    else:
        msg = "✅ เปิดระบบแล้ว\n🕕 ตอนนี้อยู่ช่วงพัก บอทจะเข้าห้องเสียงตอน 06:00 (เวลาไทย) และออกตอน 00:00 ทุกวัน"
    await interaction.followup.send(msg, ephemeral=True)


@bot.tree.command(name="disconnect", description="ยกเลิกระบบเข้าห้องเสียงอัตโนมัติ และออกจากห้อง")
@app_commands.default_permissions(administrator=True)
async def disconnect(interaction: discord.Interaction):
    bot.enabled = False
    save_state(False)
    await interaction.response.defer(ephemeral=True)
    await bot.sync_state()
    await interaction.followup.send(
        "🛑 ยกเลิกระบบออโต้แล้ว บอทออกจากห้องเสียงและจะไม่เข้าอัตโนมัติอีก (สั่ง /launch เพื่อเปิดใหม่)",
        ephemeral=True,
    )


@bot.tree.command(name="setverify", description="ส่งกล่อง Verify (ปุ่มรับยศ) ลงห้องนี้ หรือห้องที่เลือก")
@app_commands.describe(channel="ห้องที่จะส่งกล่อง Verify (ไม่ใส่ = ห้องนี้)")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def setverify(interaction: discord.Interaction, channel: discord.TextChannel = None):
    target = channel or interaction.channel
    await interaction.response.defer(ephemeral=True)

    role = interaction.guild.get_role(VERIFY_ROLE_ID)
    if role is None:
        return await interaction.followup.send(f"ไม่พบยศ ID `{VERIFY_ROLE_ID}` ในเซิร์ฟเวอร์นี้", ephemeral=True)

    me = interaction.guild.me
    if role >= me.top_role or role.managed:
        return await interaction.followup.send(
            f"ยศบอทต้องอยู่**เหนือ** {role.mention} ใน Server Settings > Roles ไม่งั้นแอดยศไม่ได้",
            ephemeral=True,
        )
    if not me.guild_permissions.manage_roles:
        return await interaction.followup.send("บอทต้องมีสิทธิ์ **Manage Roles**", ephemeral=True)

    perms = target.permissions_for(me)
    if not (perms.view_channel and perms.send_messages and perms.attach_files):
        return await interaction.followup.send(
            f"บอทต้องมีสิทธิ์ View Channel / Send Messages / Attach Files ใน {target.mention}",
            ephemeral=True,
        )

    try:
        file = discord.File(VERIFY_BANNER, filename=VERIFY_BANNER_NAME)
    except OSError:
        return await interaction.followup.send(f"ไม่พบไฟล์ `assets/{VERIFY_BANNER_NAME}`", ephemeral=True)

    await target.send(embed=build_verify_embed(), view=VerifyView(), file=file)
    await interaction.followup.send(f"ส่งกล่อง Verify ไปที่ {target.mention} แล้ว (แอดยศ {role.mention})", ephemeral=True)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("ไม่พบ BOT_TOKEN ใน Environment Variables")
    bot.run(TOKEN)

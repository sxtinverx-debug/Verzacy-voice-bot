# Verzacy Voice Bot

บอทเข้า-ออกห้องเสียงอัตโนมัติทุกวัน (เวลาไทย)

| เวลา | การทำงาน |
|------|----------|
| 06:00 | เข้าห้องเสียง |
| 00:00 | ตัดการเชื่อมต่อ |

วนซ้ำทุกวัน ห้องเดิม (ค่าเริ่มต้น ID `1570066364595572787`)

## คำสั่ง (แอดมินเท่านั้น)

- `/launch` เปิดระบบออโต้ (ถ้าอยู่ในช่วง 06:00–23:59 จะเข้าห้องทันที)
- `/disconnect` ยกเลิกระบบออโต้ และออกจากห้อง
- `/setverify [channel]` ส่งกล่อง Verify (Embed ขนาดเล็กแบบ Ticket + แบนเนอร์ GIF + ปุ่มสีเทา "กดปุ่มเพื่อรับยศ") ลงห้องที่เลือก (ไม่ใส่ = ห้องที่พิมพ์คำสั่ง) กดปุ่มแล้วบอทแอดยศให้ทันที ปุ่มใช้ได้ต่อเนื่องแม้บอทรีสตาร์ท

## ตั้งค่า (Environment Variables)

คัดลอก `.env.example` เป็น `.env` เมื่อรันในเครื่อง ส่วน Railway ให้ใส่ที่แท็บ **Variables**

| ตัวแปร | จำเป็น | คำอธิบาย |
|--------|--------|----------|
| `BOT_TOKEN` | ใช่ | Token ของบอท |
| `VOICE_CHANNEL_ID` | ไม่ | ID ห้องเสียง (ค่าเริ่มต้นตามตารางด้านบน) |
| `AUTO_ENABLED` | ไม่ | `true` = เปิดระบบเองหลังรีสตาร์ท (แนะนำบน Railway) |
| `VERIFY_ROLE_ID` | ไม่ | ID ยศที่แอดให้หลังกดปุ่ม (ค่าเริ่มต้น `1526959285601308762`) |
| `STATE_FILE` | ไม่ | path ไฟล์สถานะ ถ้าผูก Volume เช่น `/data/state.json` |

> ห้าม commit `.env` หรือวาง token ลง GitHub (มี `.gitignore` กันไว้แล้ว)

## ตั้งค่าใน Discord Developer Portal

1. Bot > Reset Token แล้วนำไปใส่ `BOT_TOKEN`
2. ไม่ต้องเปิด Privileged Intents
3. OAuth2 > URL Generator ติ๊ก scope `bot` และ `applications.commands`
4. ให้สิทธิ์บอทในห้องเสียง: View Channel, Connect, Speak
5. สำหรับ `/setverify`: บอทต้องมีสิทธิ์ **Manage Roles** และ **ยศของบอทต้องอยู่เหนือยศ Verify** ใน Server Settings > Roles

## รันในเครื่อง

```
pip install -r requirements.txt
python main.py
```

## Deploy บน Railway

1. อัปโหลดโค้ดขึ้น GitHub
2. Railway > New Project > Deploy from GitHub repo
3. ใส่ Variables ตามตารางด้านบน
4. Railway จะรัน `worker: python main.py` ตาม `Procfile`
5. พิมพ์ `/launch` ในดิสคอสครั้งแรก (หรือใส่ `AUTO_ENABLED=true` ให้เปิดเอง)

## โครงสร้างไฟล์

```
main.py            โค้ดบอททั้งหมด
assets/            verify_identity_banner.gif (แบนเนอร์กล่อง Verify)
requirements.txt   ไลบรารี (discord.py[voice], PyNaCl, davey, tzdata)
Procfile           คำสั่งรันบน Railway
nixpacks.toml      กำหนด Python 3.12
.env.example       ตัวอย่างตัวแปร
```

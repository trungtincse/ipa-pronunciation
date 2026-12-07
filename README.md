# ipa-pronunciation

Ứng dụng local để luyện phát âm tiếng Anh: nhập câu → hiện phiên âm **IPA** (từng từ và cả câu), đọc bằng **giọng Anh Mỹ** với [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), và dịch sang tiếng Việt bằng Google Translate.

## Cài đặt & chạy

Yêu cầu: Python 3.10–3.12, gói `python3-venv` (Ubuntu: `sudo apt install python3.12-venv`).

```bash
./run.sh
```

Mở http://127.0.0.1:8000. Lần chạy đầu sẽ tải model Kokoro (~330 MB) từ Hugging Face và model spaCy `en_core_web_sm`. Sau đó phần phiên âm và đọc chạy offline; riêng phần dịch cần mạng.

## Tính năng

- Phiên âm IPA theo quy ước **Cambridge Dictionary (US)**: dấu trọng âm đặt trước âm tiết, `.` tách âm tiết, `r e t̬ ɚ ɝː`, trường âm `iː uː ɑː ɔː`. Ví dụ: water `/ˈwɑː.t̬ɚ/`, pronunciation `/prəˌnʌn.siˈeɪ.ʃən/`. Kèm phoneme gốc của Kokoro (misaki).
- Phiên âm kiểu **Merriam-Webster** ngay bên dưới: water `\ˈwȯ-tər\`, pronunciation `\prə-ˌnən-sē-ˈā-shən\`.
- Dịch từng câu sang tiếng Việt bằng Google Translate (bật/tắt bằng ô "Dịch tiếng Việt"; khi bật, câu được gửi lên Google). Mặc định dùng endpoint web miễn phí, không cần key. Nếu có key Cloud Translation API thì chạy `GOOGLE_TRANSLATE_API_KEY=... ./run.sh` để dùng API chính thức.
- Bấm **Phiên âm & dịch** (Ctrl+Enter) chỉ để phiên âm và dịch, chưa tạo giọng. Khi muốn nghe thì bấm **🔊 Đọc** (Alt+Enter).
- Bấm vào từng từ để nghe riêng từ đó.
- Chọn giọng (12 giọng Mỹ nam/nữ) và tốc độ đọc 0.5×–1.5×.
- Chạy được trên CPU.

## Cấu trúc

- `app.py`: FastAPI server, gọi `KPipeline(lang_code="a")` để tạo phoneme và âm thanh.
- `ipa.py`: chuyển phoneme misaki → IPA kiểu Cambridge US và ký hiệu Merriam-Webster (`python3 ipa.py` để chạy test).
- `translate.py`: dịch Anh → Việt qua Google Translate.
- `static/index.html`: giao diện web.

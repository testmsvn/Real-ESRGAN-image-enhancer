from __future__ import annotations

import base64
import hashlib
import html
import io
import time
import uuid
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from enhancer import APP_DATA_DIR, ImageValidationError, enhance_image, load_validated_image


st.set_page_config(
    page_title="AI Image Enhancer - Real-ESRGAN",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="collapsed",
)
st.markdown(
    """
    <style>
      [data-testid="stHeader"], [data-testid="stToolbar"], footer { visibility: hidden; height: 0; }
      .block-container { padding: 1rem 2rem 1rem; max-width: 1600px; }
      h1 { font-size: 1.55rem !important; margin: 0 0 .15rem !important; }
      [data-testid="stCaptionContainer"] { margin-bottom: .6rem; }
      [data-testid="stHorizontalBlock"] { align-items: stretch; gap: 1.2rem; }
      [data-testid="stColumn"] { min-width: 0; }
      [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
        background: #f6f7fb; border: 1px solid #e6e8ef; border-radius: 16px;
        padding: 1rem 1.1rem .8rem;
      }
      [data-testid="stFileUploader"] section { padding: .5rem; }
      [data-testid="stButton"] button, [data-testid="stDownloadButton"] button { min-height: 2.8rem; }
      [data-testid="stSelectbox"] { margin-bottom: .4rem; }
      .panel-heading { font-size: 1.08rem; font-weight: 700; margin: .1rem 0 .25rem; color: #171923; }
      .panel-help { color: #6b7280; font-size: .85rem; margin: 0 0 .7rem; }
      .local-badge { display: inline-block; background: #edf8f1; color: #17663a; border-radius: 99px;
        padding: .25rem .65rem; font-size: .78rem; font-weight: 600; margin: .1rem 0 .7rem; }
      .resolution-line { color: #4b5563; font-size: .84rem; margin: .15rem 0 .45rem; }
      @media (max-width: 850px) {
        .block-container { padding: .7rem .8rem 1rem; }
        [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
        [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { flex: 1 1 100%; }
      }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("AI Image Enhancer - Real-ESRGAN")
st.caption("Xử lý ảnh trên máy chủ của ứng dụng bằng Real-ESRGAN")


def _png_bytes(image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _image_panel(image_data: bytes, label: str, enhanced_data: bytes | None = None) -> str:
    image_src = "data:image/png;base64," + base64.b64encode(image_data).decode("ascii")
    escaped_label = html.escape(label)
    if enhanced_data is None:
        enhanced_src = image_src
    else:
        enhanced_src = "data:image/png;base64," + base64.b64encode(enhanced_data).decode("ascii")
    comparison = enhanced_data is not None
    slider_markup = (
        """
        <div class="before-layer" id="beforeLayer"><img src="__ORIGINAL__" alt="Original image"></div>
        <div class="split-line" id="splitLine"><span class="split-handle">↔</span></div>
        <div class="drag-control" id="dragControl" role="slider" aria-label="Compare original and enhanced images"
             aria-valuemin="0" aria-valuemax="100" aria-valuenow="50" tabindex="0"></div>
        <span class="tag tag-before">Original</span><span class="tag tag-after">Enhanced</span>
        <script>
          const stage = document.getElementById('compareStage');
          const before = document.getElementById('beforeLayer');
          const line = document.getElementById('splitLine');
          const control = document.getElementById('dragControl');
          let split = 50;
          const setSplit = (next) => {
            split = Math.max(0, Math.min(100, next));
            before.style.clipPath = `inset(0 ${100 - split}% 0 0)`;
            line.style.left = `${split}%`;
            control.setAttribute('aria-valuenow', String(Math.round(split)));
          };
          const fromPointer = (event) => {
            const rect = stage.getBoundingClientRect();
            setSplit(((event.clientX - rect.left) / rect.width) * 100);
          };
          let dragging = false;
          control.addEventListener('pointerdown', (event) => {
            dragging = true;
            control.setPointerCapture(event.pointerId);
            fromPointer(event);
          });
          control.addEventListener('pointermove', (event) => { if (dragging) fromPointer(event); });
          control.addEventListener('pointerup', () => { dragging = false; });
          control.addEventListener('pointercancel', () => { dragging = false; });
          control.addEventListener('keydown', (event) => {
            if (event.key === 'ArrowLeft') { setSplit(split - 2); event.preventDefault(); }
            if (event.key === 'ArrowRight') { setSplit(split + 2); event.preventDefault(); }
            if (event.key === 'Home') { setSplit(0); event.preventDefault(); }
            if (event.key === 'End') { setSplit(100); event.preventDefault(); }
          });
          setSplit(50);
        </script>
        """.replace("__ORIGINAL__", image_src)
        if comparison
        else f'<span class="tag tag-single">{escaped_label}</span>'
    )
    stage_content = (
        f'<img class="base-image" src="{enhanced_src}" alt="{escaped_label}">'
        f"{slider_markup}"
    )
    return f"""<!doctype html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; width: 100%; background: transparent; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
  .stage {{ position: relative; width: 100%; height: min(calc(100vh - 32px), 590px); min-height: 265px;
    overflow: hidden; border-radius: 14px; background: #11141b; box-shadow: 0 8px 28px #1720331a;
    user-select: none; }}
  .base-image, .before-layer img {{ position: absolute; inset: 0; display: block; width: 100%; height: 100%;
    object-fit: contain; pointer-events: none; }}
  .before-layer {{ position: absolute; inset: 0; overflow: hidden; clip-path: inset(0 50% 0 0); }}
  .split-line {{ position: absolute; z-index: 2; top: 0; bottom: 0; left: 50%; width: 2px;
    background: #fff; box-shadow: 0 0 5px #0008; transform: translateX(-1px); pointer-events: none; }}
  .split-handle {{ position: absolute; top: 50%; left: 50%; display: grid; place-items: center;
    width: 42px; height: 42px; border: 2px solid #fff; border-radius: 50%; color: #20242d;
    background: #fff; font-size: 20px; font-weight: 700; box-shadow: 0 2px 12px #0005;
    transform: translate(-50%, -50%); }}
  .drag-control {{ position: absolute; z-index: 3; inset: 0; cursor: ew-resize; touch-action: none; outline: none; }}
  .drag-control:focus-visible {{ box-shadow: inset 0 0 0 3px #67a7ff; }}
  .tag {{ position: absolute; z-index: 4; top: 12px; padding: 5px 9px; border-radius: 6px;
    color: white; background: #121722bb; font-size: 12px; font-weight: 650; letter-spacing: .01em;
    pointer-events: none; }}
  .tag-before {{ left: 12px; }} .tag-after {{ right: 12px; }} .tag-single {{ left: 12px; }}
  .hint {{ margin: 7px 2px 0; color: #7a8190; font-size: 12px; text-align: center; }}
  @media (max-height: 650px) {{ .stage {{ height: max(225px, calc(100vh - 58px)); min-height: 225px; }} }}
</style></head><body>
  <div class="stage" id="compareStage">{stage_content}</div>
  <div class="hint">{'Kéo thanh dọc hoặc dùng phím ← → để so sánh' if comparison else 'Ảnh gốc'}</div>
</body></html>"""


left, right = st.columns([0.32, 0.68], gap="large")
with left:
    st.markdown('<div class="panel-heading">Điều khiển</div>', unsafe_allow_html=True)
    uploaded_file = st.file_uploader(
        "Tải ảnh lên",
        type=["jpg", "jpeg", "png", "webp"],
        help="JPG, JPEG, PNG hoặc WEBP · tối đa 10 MB và 16 megapixel",
    )

    original = None
    raw_image = None
    image_id = None
    if uploaded_file is not None:
        raw_image = uploaded_file.getvalue()
        image_id = hashlib.sha256(raw_image).hexdigest()
        try:
            original = load_validated_image(raw_image)
        except ImageValidationError as exc:
            st.error(str(exc))

    scale = st.selectbox("Độ phóng đại", options=[2, 4], format_func=lambda value: f"{value}x")
    if original is not None:
        st.markdown(
            f'<div class="resolution-line">Ảnh gốc: <b>{original.width} × {original.height} px</b></div>',
            unsafe_allow_html=True,
        )

    enhance_clicked = st.button(
        "✨  Tăng cường ảnh",
        type="primary",
        width="stretch",
        disabled=original is None,
    )
    if enhance_clicked and raw_image is not None and image_id is not None:
        st.session_state.pop("enhanced_result", None)
        with st.spinner("Đang xử lý cục bộ với Real-ESRGAN…"):
            started = time.perf_counter()
            try:
                enhanced = enhance_image(raw_image, scale=scale)
                elapsed = time.perf_counter() - started
                png_data = _png_bytes(enhanced)
                output_dir = APP_DATA_DIR / "output"
                output_dir.mkdir(parents=True, exist_ok=True)
                safe_stem = Path(uploaded_file.name).stem
                output_path = output_dir / f"{safe_stem}_{scale}x_{uuid.uuid4().hex[:8]}.png"
                output_path.write_bytes(png_data)
                st.session_state.enhanced_result = {
                    "image_id": image_id,
                    "scale": scale,
                    "png": png_data,
                    "width": enhanced.width,
                    "height": enhanced.height,
                    "seconds": elapsed,
                    "output_path": str(output_path),
                }
            except (ImageValidationError, RuntimeError, ValueError, OSError) as exc:
                st.error(str(exc))

    result = st.session_state.get("enhanced_result")
    if (
        original is not None
        and result
        and result.get("image_id") == image_id
        and result.get("scale") == scale
    ):
        st.markdown(
            f'<div class="resolution-line">Ảnh sau: <b>{result["width"]} × {result["height"]} px</b>'
            f' · {result["seconds"]:.2f} giây</div>',
            unsafe_allow_html=True,
        )
        st.download_button(
            "⬇  Tải ảnh PNG",
            data=result["png"],
            file_name=f"{Path(uploaded_file.name).stem}_{result['scale']}x.png",
            mime="image/png",
            width="stretch",
        )

with right:
    st.markdown('<div class="panel-heading">Xem trước & so sánh</div>', unsafe_allow_html=True)
    current_result = st.session_state.get("enhanced_result")
    if original is None:
        st.info("Tải ảnh lên ở bảng điều khiển để bắt đầu.")
    elif current_result and current_result.get("image_id") == image_id and current_result.get("scale") == scale:
        components.html(
            _image_panel(_png_bytes(original), "Original", current_result["png"]),
            height=620,
            scrolling=False,
        )
    else:
        components.html(_image_panel(_png_bytes(original), "Ảnh gốc"), height=620, scrolling=False)

if uploaded_file is None:
    st.session_state.pop("enhanced_result", None)

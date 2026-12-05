# image-enhancer-app

A Streamlit image upscaler powered by Real-ESRGAN. Uploaded images are processed on the machine running the app and are not sent to an external inference service. The model weights download from the official [Real-ESRGAN v0.1.0 GitHub release](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.1.0) the first time the model is loaded.

## Requirements

- Python 3.10 or newer
- `requirements.txt` selects compatible CPU PyTorch, NumPy, and OpenCV versions for Python 3.10 through 3.14. To use a supported NVIDIA GPU, install the matching PyTorch and torchvision CUDA wheels from the official PyTorch selector, then install the remaining packages from `requirements.txt`.

## Install and run

From the project directory:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Open `http://localhost:8501` on this machine. Stop the server with `Ctrl+C` in the terminal. The model loads once per app process and is cached for later image requests. The first model load downloads `models/RealESRGAN_x4plus.pth`.

## Run on Windows

Install 64-bit Python 3.12 and make sure the Python Launcher (`py`) is included. Then double-click `run_windows.bat` from File Explorer. On the first launch, it creates a local `.venv` environment and installs the dependencies; later launches start the app directly. Open `http://localhost:8501` in your browser and leave the terminal window open while using the app. Press `Ctrl+C` in that window to stop it.

The Windows launcher uses the CPU-only PyTorch wheels listed in `requirements.txt`. The first enhancement downloads the Real-ESRGAN model if it is not already present, so an internet connection is needed for initial setup and model loading.

### Build a standalone Windows package

On a 64-bit Windows machine with Python 3.12 and the Python Launcher installed, run `build_windows_exe.bat`. It creates `dist\ImageEnhancer\ImageEnhancer.exe` and `dist\ImageEnhancer-Windows.zip`. Extract the ZIP, then run `ImageEnhancer.exe`; Python does not need to be installed on the target machine. The package stores its model and processed images under `%LOCALAPPDATA%\ImageEnhancer`.

The build must run on Windows because PyInstaller does not cross-compile Windows executables from Linux. The packaged folder includes PyTorch and is large; keep the full extracted folder together when running the EXE.

## Run from GitHub

GitHub Pages only hosts static websites, while this app needs Python and Real-ESRGAN. To run it online from a GitHub repository, deploy it with [Streamlit Community Cloud](https://share.streamlit.io/):

1. Push this project to a GitHub repository. Keep `app.py`, `enhancer.py`, `requirements.txt`, and `packages.txt` at the repository root. `packages.txt` installs the system OpenCV library needed on Streamlit Cloud. The CPU dependency versions are selected for the Python runtime configured for the app. The model weights are downloaded when first needed and should not be committed.
2. Sign in to Streamlit Community Cloud with GitHub and choose **Create app**.
3. Select the repository and branch, set the main file to `app.py`, then deploy.

Community Cloud runs the app on its server, so uploaded images are sent to that server for processing. The first enhancement downloads the model and can take a while. The app uses CPU inference, which may be slow for large images; files saved in `output/` are temporary on hosted instances, so download each result from the app before its instance restarts.

If you have not pushed this folder to GitHub yet, create an empty repository on GitHub, then run these commands from the project folder (replace the URL with your repository URL):

```bash
git init
git add .
git commit -m "Prepare image enhancer app"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

## Use

Upload a JPG, JPEG, PNG, or WEBP image up to 10 MB and 16 megapixels, choose 2x or 4x, then select **Enhance Image**. The controls sit to the left of a large preview. After processing, drag the comparison line across the image to reveal the original and enhanced versions. Results are saved as PNG files in `output/` and available through the download button. EXIF orientation is applied before processing; PNG alpha is retained by Real-ESRGAN.

CPU inference is supported and can take several minutes for large images. GPU inference uses CUDA automatically when PyTorch detects it. Tiled inference limits memory use.

## Tests

```bash
pytest
```

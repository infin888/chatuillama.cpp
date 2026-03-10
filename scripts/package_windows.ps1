param()

python -m pip install --upgrade pip
python -m pip install pyinstaller
pyinstaller --noconfirm --name LocalChat --onefile --windowed --paths src src/localchat/__main__.py
Write-Host "Built dist/LocalChat.exe"

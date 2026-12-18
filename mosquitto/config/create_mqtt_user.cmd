@echo off
setlocal

if exist "mosquitto\config\passwd" (
    echo Password file already exists.
    echo To avoid overwriting it, this script will stop.
    echo Use the Mosquitto password utility to add or update a user.
    pause
    exit /b 1
)

set /p MQTT_USER=Enter MQTT username [warehouse_user]:
if "%MQTT_USER%"=="" set MQTT_USER=warehouse_user

echo.
echo You will be asked to enter the password twice.
echo The password will not be written into this script.
docker run --rm -it -v "%cd%\mosquitto\config:/mosquitto/config" eclipse-mosquitto:2.0.22 mosquitto_passwd -c /mosquitto/config/passwd "%MQTT_USER%"

if errorlevel 1 (
    echo.
    echo ERROR: Could not create the MQTT password file.
    pause
    exit /b 1
)

echo.
echo MQTT password file created successfully.
echo Keep mosquitto\config\passwd private. Do not commit it to Git.
pause

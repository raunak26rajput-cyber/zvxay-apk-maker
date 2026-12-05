FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive \
    JAVA_HOME=/opt/jdk \
    WEB2APK_JAVA_HOME=/opt/jdk \
    ANDROID_HOME=/opt/android-sdk \
    PATH=/opt/jdk/bin:$PATH \
    _JAVA_OPTIONS=-Xmx256m

RUN apt-get update && apt-get install -y --no-install-recommends \
      curl unzip zip fonts-dejavu-core ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# JDK 17 (Temurin)
RUN curl -L -o /tmp/jdk.tar.gz "https://api.adoptium.net/v3/binary/latest/17/ga/linux/x64/jdk/hotspot/normal/eclipse" \
    && mkdir -p /opt/jdk && tar -xzf /tmp/jdk.tar.gz -C /opt/jdk --strip-components=1 \
    && rm /tmp/jdk.tar.gz

# Android SDK: platform 34 + build-tools 34.0.0
RUN curl -L -o /tmp/cmdtools.zip "https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip" \
    && mkdir -p /opt/android-sdk/cmdline-tools/latest \
    && cd /tmp && unzip -q cmdtools.zip \
    && cp -r cmdline-tools/* /opt/android-sdk/cmdline-tools/latest/ \
    && rm -rf /tmp/cmdtools.zip /tmp/cmdline-tools \
    && yes | /opt/android-sdk/cmdline-tools/latest/bin/sdkmanager --sdk_root=/opt/android-sdk --licenses >/dev/null \
    && /opt/android-sdk/cmdline-tools/latest/bin/sdkmanager --sdk_root=/opt/android-sdk "platforms;android-34" "build-tools;34.0.0" >/dev/null

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py builder.py ./

CMD gunicorn --bind 0.0.0.0:${PORT:-8090} --workers 1 --threads 8 --timeout 120 app:app

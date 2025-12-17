import machine
from machine import Pin, I2C, PWM
import time
from ssd1306 import SSD1306_I2C
import network
import socket
import urequests


## WIFI
ssid = "yoshidaiot"
passwd = "iotpasswd"
##ssid = "foriot"
##passwd = "iotpassword"
server_port = 80

wifi = network.WLAN( network.STA_IF )
wifi.active( True )
wifi.connect( ssid, passwd )

while wifi.isconnected() == False:
    print("Try to connect wifi network.")
    time.sleep( 1 )

wifi_status = wifi.ifconfig()
print( "Connected network." )
print( "IP Address:{}  Netmask:{}".format( wifi_status[0], wifi_status[1] ) )
print( "Default Gateway:{}  Name Server:{}".format( wifi_status[2], wifi_status[3] ) )

## Telegram Bot
BOT_TOKEN = "8345795310:AAHMfEPKEiqYcERlT_Pf34uqGfZr8CxLuUM"
CHAT_ID = "8272000850"
URL = "https://api.telegram.org/bot{}/sendMessage".format(BOT_TOKEN)

def send_telegram(msg):
    try:
        response = urequests.post(URL,
            json={"chat_id": CHAT_ID, "text": msg},
            headers={"Content-Type": "application/json"})
        response.close()
    except Exception as e:
        print("Telegram Error:", e)

## 温度センサー

I2C_SDA = 16
I2C_SCL = 17
I2C_CH = 0
I2C_ADDR = 0x48
i2c_temp = I2C( I2C_CH, scl=Pin(I2C_SCL), sda=Pin(I2C_SDA), freq=100000 )
i2c_temp.scan()
i2c_temp.writeto_mem( I2C_ADDR, 0x03, bytes( [0x80] ) )

## 光センサー
PTR_PIN = 0
ptr = machine.ADC( PTR_PIN )

## OLED

WIDTH  = 128
HEIGHT = 64
I2C_SDA2 = 6
I2C_SCL2 = 7
I2C_CH2 = 1
i2c_oled = I2C( I2C_CH2, scl=Pin(I2C_SCL2), sda=Pin(I2C_SDA2) )
oled = SSD1306_I2C( WIDTH, HEIGHT, i2c_oled )
oled.fill( 0 )

# LED
LED_PIN = 15
led = PWM(Pin(LED_PIN))
led.freq(1000)
duty = 0

## 赤外線センサー
PIR_PIN = 14
pir = Pin( PIR_PIN, Pin.IN )
## web_ser

s = socket.socket()
s.bind( ( '0.0.0.0', server_port ) )
s.listen( 1 )

web_html = """<!DOCTYPE html>
<html>
<head>
    <title>Test Page</title>
    <meta http-equiv="refresh" content="1">
</head>
<body>
    <p>Temp:<!--TEMP--></p>
    <p>brightness:<!--VOLT--></p>
    <h2>LED Control</h2>
    <h2>Mode:<!--MODE--></h2>
    <form method="GET" action="/">
        <input type="submit" name="cmd" value="ON">
        <input type="submit" name="cmd" value="OFF">
        <input type="submit" name="brightless" value="Dark">
        <input type="submit" name="brightless" value="Normal">
        <input type="submit" name="brightless" value="Bright">
        <input type="submit" name="mode" value="Auto">
        <input type="submit" name="mode" value="Manual">
        
    </form>
    
</body>
</html>
"""

mode = "Manual"

while True:
    ## 温度センサー
    raw = i2c_temp.readfrom_mem( I2C_ADDR, 0x00, 2 )
    msb = raw[0]
    lsb = raw[1]
    temp = ( msb << 8 ) | lsb
    if( temp >= 32768 ):
        temp = temp - 65536
    temp = temp / 128
    
    print( "Temperature:{:.1f}C".format( temp ) )
    
    ## 光センサー
    value = ptr.read_u16()
    volt = value / 65536 * 3.3
    print( "Volt:{}V".format( volt ) )
    

    
    ## OLED
    oled.fill( 0 )
    oled.text( "Temp:{:.1f}C".format( temp ), 5, 5 )
    oled.text( "Volt:{:.2f}V".format( volt ), 5, 15 )
    oled.show()
    
    
    
    try:
        ( cl, addr ) = s.accept()
        print( "Request form {}".format( addr ) )
        req = cl.recv( 1024 )
        
        buf = str( req, 'utf-8' )
        req_line = buf.split( '\r\n' )[0]
        parts = req_line.split(' ') #GET /?cmd=ON HTTP/1.1
        
        if len(parts) > 1:
            path = parts[1]
            # ---- 處理 Mode 切換 ----
            if path == "/?mode=Auto":
                mode = "Auto"
            elif path == "/?mode=Manual":
                mode = "Manual"
                
        if mode == "Manual":
            if len(parts) > 1:
                path = parts[1]
                if path == "/?cmd=ON":
                    led.duty_u16(65535)
                    print("LED ON.")
                if path == "/?cmd=OFF":
                    led.duty_u16(0)
                    print("LED OFF.")
                if path == "/?brightless=Dark":
                    duty = 20
                    pwm_out = int (duty / 100 * 65535)
                    led.duty_u16(pwm_out)
                if path == "/?brightless=Normal":
                    duty = 50
                    pwm_out = int (duty / 100 * 65535)
                    led.duty_u16(pwm_out)
                if path == "/?brightless=Bright":
                    duty = 80
                    pwm_out = int (duty / 100 * 65535)
                    led.duty_u16(pwm_out)
                if path == "/?mode=Auto":
                    mode = "Auto"

        if mode == "Auto":
            print("AutoMode")
            if volt > 0.3:
                led.duty_u16(655)
            if volt < 0.3:
                led.duty_u16(60000)
            ## 赤外線センサー
            value = pir.value()
            if( value == 1 ):
                print ( "Visitor." )
                led.duty_u16(65535)
                send_telegram("Visitor detected!")
               
        
        out_html = web_html.replace("<!--TEMP-->", "{:.1f}C".format(temp))
        out_html = out_html.replace("<!--VOLT-->", "{:.2f}V".format(volt))
        out_html = out_html.replace("<!--MODE-->",mode)
        
       
        cl.send( "HTTP/1.0 200 OK\r\nContent-type: text/html\r\n\r\n" )
        cl.send( out_html )
        cl.close()        
    except OSError as e:
        pass
    
    time.sleep(1)




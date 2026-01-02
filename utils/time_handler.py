from dateutil import parser
from datetime import datetime, timedelta, timezone
import re

class TimeHandler:
    def __init__(self):
        self.timezone = timezone(timedelta(hours=7))
        
    def normalize_timezone(self, strtime : str):
        return re.sub(
            r"GMT([+-]\d{1,2})",
            lambda m: f"{int(m.group(1)):02d}:00" if "-" in m.group(1) else f"+{int(m.group(1)):02d}:00",
            strtime
        )
        
    def convert_time(self, strtime : str):
        if isinstance(strtime, datetime):
            dt = strtime
        else:
            strtime = self.normalize_timezone(strtime)
            dt = parser.parse(strtime)

        # Nếu datetime có tzinfo thì giữ nguyên, chỉ chuyển sang VN nếu là UTC
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=self.timezone)
        else:
            dt = dt.astimezone(self.timezone)
        return dt
    
    def to_display(self, strtime: str):
        dt = self.convert_time(strtime)
        return dt.strftime("%d/%m/%Y %H:%M")
    
    def to_iso(self, strtime: str):
        dt = self.convert_time(strtime)
        return dt.isoformat(timespec="seconds")
    
    def iso_now(self):
        now = datetime.now(self.timezone)
        return now.isoformat(timespec="seconds")
    
    def dt_now(self):
        return datetime.now(self.timezone)
    
    def dt_now_display(self):
        dt = self.dt_now()
        dt1 = self.convert_time(dt)
        return dt1.strftime("%Y-%m-%d %H:%M")
    
    def iso_days_ago(self, days: int):
        now = self.dt_now()
        past = now - timedelta(days=days)
        return past.isoformat(timespec="seconds")
    
    def to_date(self, strtime: str):
        """
        Chuẩn hóa chuỗi thời gian sang định dạng ngày yyyy-MM-dd (giữ đúng timezone)
        """
        dt = self.convert_time(strtime)
        return dt.date().isoformat()

    
# Init
time_handler = TimeHandler()
now = time_handler.dt_now_display()
        
        
        
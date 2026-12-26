from datetime import datetime, timedelta
from enum import Enum
import math


# ==========================================
# 1. 常數與自訂例外 (Enums & Exceptions)
# ==========================================

class SpotType(Enum):
    """車位類型"""
    GENERAL = "General"      # 一般車位
    EV = "EV"                # 電動車位
    DISABLED = "Disabled"    # 身障車位


class VehicleType(Enum):
    """車輛動力類型"""
    FUEL = "Fuel"            # 燃油車
    EV = "EV"                # 電動車


class BlacklistVehicleException(Exception):
    """黑名單車輛警示例外"""
    pass


# ==========================================
# 2. 實體領域模型 (Domain Models)
# ==========================================

class Vehicle:
    """車輛實體類別"""
    def __init__(self, plate_number: str, vehicle_type: VehicleType, 
                 wallet_balance: float = 0.0, auto_pay_enabled: bool = False):
        self.plate_number = plate_number.strip().upper()
        self.vehicle_type = vehicle_type
        self.wallet_balance = wallet_balance
        self.auto_pay_enabled = auto_pay_enabled

    def deduct(self, amount: float) -> bool:
        """扣款操作，餘額足夠則扣除並回傳 True，否則回傳 False"""
        if self.wallet_balance >= amount:
            self.wallet_balance -= amount
            return True
        return False


class ParkingSession:
    """單次停車會話紀錄"""
    def __init__(self, vehicle: Vehicle, spot_type: SpotType, entry_time: datetime):
        self.vehicle = vehicle
        self.spot_type = spot_type
        self.entry_time = entry_time


# ==========================================
# 3. 核心停車場管理系統 (Core Controller)
# ==========================================

class SmartParkingLot:
    """智慧停車場控制器"""
    
    RATE_REGULAR = 40.0         # 平日白天費率 (元/小時)
    RATE_PEAK_OR_NIGHT = 60.0   # 尖峰/假日/夜間費率 (元/小時)
    EV_OCCUPY_PENALTY = 200.0   # 燃油車佔用 EV 車位之懲罰金

    def __init__(self, total_spots: int = 20):
        self.total_spots = total_spots
        self.active_sessions: dict[str, ParkingSession] = {}
        self.blacklist: set[str] = {"BAD-9999", "SUS-0001", "THEFT-007"}
        self.monthly_members: set[str] = {"VIP-8888", "MEM-1234"}

    def add_to_blacklist(self, plate: str):
        """新增車牌至黑名單"""
        plate = plate.strip().upper()
        self.blacklist.add(plate)
        print(f"[系統訊息] 已將車牌 {plate} 加入黑名單。")

    def add_monthly_member(self, plate: str):
        """新增月租 VIP 車牌"""
        plate = plate.strip().upper()
        self.monthly_members.add(plate)
        print(f"[系統訊息] 已將車牌 {plate} 加入月租 VIP 會員。")

    def _calculate_hourly_rate(self, dt: datetime) -> tuple[float, str]:
        """動態費率判斷"""
        is_weekend = dt.weekday() >= 5
        is_daytime = 8 <= dt.hour < 18

        if is_weekend:
            return self.RATE_PEAK_OR_NIGHT, "假日全天尖峰"
        elif not is_daytime:
            return self.RATE_PEAK_OR_NIGHT, "平日夜間尖峰"
        else:
            return self.RATE_REGULAR, "平日日間離峰"

    def vehicle_enter(self, vehicle: Vehicle, spot_type: SpotType, entry_time: datetime = None) -> bool:
        """車輛進場流程"""
        plate = vehicle.plate_number
        if entry_time is None:
            entry_time = datetime.now()

        # 1. 黑名單檢查
        if plate in self.blacklist:
            print(f"\n[ALERT] 車輛 {plate} 屬於黑名單車輛，拒絕開閘並通報保全！")
            raise BlacklistVehicleException(f"車輛 {plate} 位於管制黑名單內。")

        # 2. 容量檢查
        if len(self.active_sessions) >= self.total_spots:
            print(f"\n[警告] 停車場已滿位，無法進場 (車牌: {plate})。")
            return False

        # 3. 避免重複入場
        if plate in self.active_sessions:
            print(f"\n[錯誤] 車牌 {plate} 已在場內，阻擋重複進場！")
            return False

        session = ParkingSession(vehicle, spot_type, entry_time)
        self.active_sessions[plate] = session

        vip_tag = " [月租 VIP 會員]" if plate in self.monthly_members else ""
        print("\n" + "-"*45)
        print(f"[進場成功] 車牌: {plate}{vip_tag} ({vehicle.vehicle_type.value})")
        print(f"進場時間: {entry_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"停放車位: {spot_type.value} 車位")
        print("硬體狀態: [柵門升起] >>> 車輛通過 >>> [柵門降下]")
        print(f"剩餘車位: {self.total_spots - len(self.active_sessions)} / {self.total_spots}")
        print("-"*45)
        return True

    def vehicle_exit(self, plate: str, exit_time: datetime = None, shopping_amount: float = 0.0) -> dict:
        """車輛出場與計費結算流程"""
        plate = plate.strip().upper()
        if exit_time is None:
            exit_time = datetime.now()

        if plate not in self.active_sessions:
            print(f"\n[錯誤] 查無車牌 {plate} 的在場紀錄，阻擋出場！")
            return {}

        session = self.active_sessions[plate]
        vehicle = session.vehicle
        entry_time = session.entry_time

        # 1. 計算停車時間（向上取整至小時）
        duration = exit_time - entry_time
        total_seconds = max(0, duration.total_seconds())
        parked_hours = math.ceil(total_seconds / 3600)
        if parked_hours == 0:
            parked_hours = 1

        # 2. 差別車位判定與佔用懲罰金
        penalty_fee = 0.0
        is_ev_violation = (session.spot_type == SpotType.EV and vehicle.vehicle_type == VehicleType.FUEL)
        if is_ev_violation:
            penalty_fee = self.EV_OCCUPY_PENALTY

        # 3. 判斷月租 VIP 與消費折抵
        is_vip = plate in self.monthly_members
        hourly_rate, rate_category = self._calculate_hourly_rate(entry_time)
        discount_hours = 0
        discount_amount = 0.0

        if is_vip:
            base_fee = 0.0
            billable_hours = 0
        else:
            discount_hours = int(shopping_amount // 500)
            billable_hours = max(0, parked_hours - discount_hours)
            base_fee = billable_hours * hourly_rate
            discount_amount = (parked_hours - billable_hours) * hourly_rate

        total_due = base_fee + penalty_fee

        # 4. 支付處理
        payment_status = "PENDING"
        gate_opened = False

        if total_due == 0:
            payment_status = "FREE_PASS"
            gate_opened = True
        elif vehicle.auto_pay_enabled:
            if vehicle.deduct(total_due):
                payment_status = "AUTO_PAID_SUCCESS"
                gate_opened = True
            else:
                payment_status = "AUTO_PAY_FAILED_INSUFFICIENT_FUNDS"
        else:
            payment_status = "MANUAL_PAY_REQUIRED"

        # 5. 輸出結算明細
        print("\n" + "="*52)
        print(f"【結帳離場通知】車牌: {plate}" + (" [VIP 月租會員]" if is_vip else ""))
        print(f"進場時間: {entry_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"出場時間: {exit_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"實際停放: {parked_hours} 小時 (時段判定: {rate_category})")

        if is_vip:
            print("會員優惠: 月租 VIP 通行，免收基本停車費！")
        else:
            print(f"原基本費率: {hourly_rate} 元/小時")
            if shopping_amount > 0:
                print(f"消費折抵: 憑消費 NT$ {shopping_amount:.0f} 折抵 {discount_hours} 小時 (現省 NT$ {discount_amount:.0f})")
            print(f"折抵後時數: {billable_hours} 小時 | 應付基本費: NT$ {base_fee:.0f}")

        if is_ev_violation:
            print(f"⚠️ [違規佔用] 燃油車佔用 EV 充電車位，加收罰金: NT$ {penalty_fee:.0f}")

        print(f"總計應收金額: NT$ {total_due:.0f}")
        print("-" * 52)

        # 6. 放行判斷
        if payment_status == "FREE_PASS":
            print("支付狀態: 無需繳費")
            print("閘門控制: [自動放行] 柵門開啟 >>> 車輛離場 >>> 柵門降下")
            del self.active_sessions[plate]
        elif payment_status == "AUTO_PAID_SUCCESS":
            print(f"支付方式: 電子自動扣款成功 (錢包餘額: NT$ {vehicle.wallet_balance:.0f})")
            print("閘門控制: [自動放行] 柵門開啟 >>> 車輛離場 >>> 柵門降下")
            del self.active_sessions[plate]
        else:
            if payment_status == "AUTO_PAY_FAILED_INSUFFICIENT_FUNDS":
                print(f"扣款失敗: 錢包餘額不足 (餘額: NT$ {vehicle.wallet_balance:.0f})")
            print("提示訊息: [請至繳費機補繳] 繳費完成前柵門保持關閉。")
            # 提供 Demo 時可選擇是否現場補繳完成離場
            pay_now = input("是否模擬立即於繳費機完成補繳並離場？(y/n): ").strip().lower()
            if pay_now == 'y':
                print("繳費狀態: 現場現金/刷卡補繳成功！")
                print("閘門控制: [柵門升起] >>> 車輛離場 >>> [柵門降下]")
                del self.active_sessions[plate]
                gate_opened = True

        print("="*52)
        return {"plate": plate, "total_due": total_due, "payment_status": payment_status, "gate_opened": gate_opened}

    def display_status(self):
        """顯示目前場內車況與系統清單"""
        print("\n" + "="*52)
        print(f"【即時場內車況看板】剩餘車位: {self.total_spots - len(self.active_sessions)} / {self.total_spots}")
        if not self.active_sessions:
            print("目前場內無車輛。")
        else:
            for plate, session in self.active_sessions.items():
                v_type = session.vehicle.vehicle_type.value
                s_type = session.spot_type.value
                t_str = session.entry_time.strftime('%Y-%m-%d %H:%M:%S')
                vip_str = " [VIP]" if plate in self.monthly_members else ""
                print(f"- 車牌: {plate}{vip_str} | 車種: {v_type} | 車位: {s_type} | 進場: {t_str}")
        print("-"*52)
        print(f"目前黑名單: {', '.join(sorted(self.blacklist))}")
        print(f"月租 VIP 會員: {', '.join(sorted(self.monthly_members))}")
        print("="*52)


# ==========================================
# 4. 互動式選單介面 (CLI Menu)
# ==========================================

def main():
    system = SmartParkingLot(total_spots=10)

    while True:
        print("\n╔════════════════════════════════════╗")
        print("║     智慧停車場管理系統             ║")
        print("╠════════════════════════════════════╣")
        print("║  1. 車輛進場                       ║")
        print("║  2. 車輛出場與結帳 (支援消費折抵)  ║")
        print("║  3. 查詢場內車況 / VIP / 黑名單    ║")
        print("║  4. 管理功能：新增 VIP / 黑名單    ║")
        print("║  5. 離開系統                       ║")
        print("╚════════════════════════════════════╝")

        choice = input("請選擇功能 (1-5): ").strip()

        if choice == '1':
            plate = input("請輸入進場車牌 (例如 ABC-1234，預設黑名單 BAD-9999，VIP 為 VIP-8888): ").strip()
            if not plate:
                print("[提示] 車牌不可為空！")
                continue

            print("請選擇動力類型: 1. 燃油車 (Fuel)  2. 電動車 (EV)")
            vt_input = input("請輸入 (1 或 2，預設 1): ").strip()
            v_type = VehicleType.EV if vt_input == '2' else VehicleType.FUEL

            print("請選擇停放車位: 1. 一般 (General)  2. 電動車 (EV)  3. 身障 (Disabled)")
            st_input = input("請輸入 (1-3，預設 1): ").strip()
            if st_input == '2':
                s_type = SpotType.EV
            elif st_input == '3':
                s_type = SpotType.DISABLED
            else:
                s_type = SpotType.GENERAL

            auto_pay_input = input("是否綁定電子自動扣款？(y/n，預設 n): ").strip().lower()
            auto_pay = (auto_pay_input == 'y')
            balance = 0.0
            if auto_pay:
                try:
                    balance = float(input("請輸入車主錢包餘額 (NT$): ").strip())
                except ValueError:
                    print("[提示] 金額格式錯誤，預設為 0 元。")
                    balance = 0.0

            car = Vehicle(plate, v_type, wallet_balance=balance, auto_pay_enabled=auto_pay)
            try:
                system.vehicle_enter(car, s_type)
            except BlacklistVehicleException as err:
                print(f"[系統攔截紀錄] {err}")

        elif choice == '2':
            plate = input("請輸入出場車牌: ").strip()
            if not plate:
                print("[提示] 車牌不可為空！")
                continue

            # 方便 Demo 展示，允許直接輸入模擬停留小時數
            sim_hours_input = input("請輸入模擬停車時數 (直接按 Enter 則依真實時間計算): ").strip()
            if sim_hours_input:
                try:
                    sim_hours = float(sim_hours_input)
                    session = system.active_sessions.get(plate.upper())
                    if session:
                        exit_time = session.entry_time + timedelta(hours=sim_hours)
                    else:
                        exit_time = datetime.now()
                except ValueError:
                    print("[提示] 時數格式錯誤，改依真實時間計算。")
                    exit_time = datetime.now()
            else:
                exit_time = datetime.now()

            shopping_input = input("請輸入館內消費折抵金額 (無消費請直接按 Enter): ").strip()
            try:
                shopping_amount = float(shopping_input) if shopping_input else 0.0
            except ValueError:
                print("[提示] 金額格式錯誤，預設折抵金額為 0。")
                shopping_amount = 0.0

            system.vehicle_exit(plate, exit_time=exit_time, shopping_amount=shopping_amount)

        elif choice == '3':
            system.display_status()

        elif choice == '4':
            sub_choice = input("請選擇: 1. 新增月租 VIP 會員  2. 新增黑名單車牌: ").strip()
            target_plate = input("請輸入要加入的車牌號碼: ").strip()
            if not target_plate:
                print("[提示] 車牌不可為空！")
                continue
            if sub_choice == '1':
                system.add_monthly_member(target_plate)
            elif sub_choice == '2':
                system.add_to_blacklist(target_plate)
            else:
                print("[提示] 無效的選項。")

        elif choice == '5':
            print("感謝使用智慧停車場管理系統，系統已關閉。")
            break

        else:
            print("[提示] 輸入無效，請重新輸入 1 到 5 之間的數字。")


if __name__ == "__main__":
    main()
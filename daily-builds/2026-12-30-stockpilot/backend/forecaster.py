"""StockPilot 수요예측 및 예상 품절일 계산 모듈."""

import datetime
import math
import statistics


FORECAST_METHODS = ("auto", "ma", "ses", "holt", "seasonal")


def _clamp_alpha(alpha: float) -> float:
    """평활 계수를 0 초과 1 이하로 제한한다."""
    return min(1.0, max(1e-10, float(alpha)))


def _nonnegative_series(series: list[float]) -> list[float]:
    """원본을 변경하지 않고 음수 수요를 0으로 보정한다."""
    return [max(0.0, float(value)) for value in series]


def _rmse(series: list[float], fitted: list[float]) -> float:
    """실측값과 적합값 사이의 평균제곱근오차를 계산한다."""
    if not series:
        return 0.0

    squared_errors = (
        (actual - predicted) ** 2
        for actual, predicted in zip(series, fitted)
    )
    return math.sqrt(math.fsum(squared_errors) / len(series))


def _deseasonalize(
    series: list[float],
    factors: list[float],
) -> list[float]:
    """계절지수를 제거하고 지수가 0인 구간의 나눗셈을 방어한다."""
    period = len(factors)
    result = []

    for index, value in enumerate(series):
        factor = factors[index % period]
        result.append(value / factor if factor > 0.0 else 0.0)

    return result


def z_value(service_level: float) -> float:
    """목표 서비스 수준에 대응하는 표준정규분포 분위수를 반환한다."""
    level = min(0.9999, max(0.50, float(service_level)))
    return round(statistics.NormalDist().inv_cdf(level), 4)


def moving_average(
    series: list[float],
    window: int = 7,
) -> list[float]:
    """각 시점의 직전 관측값을 이용한 이동평균 예측값을 반환한다."""
    if not series:
        return []

    window = max(1, int(window))
    values = _nonnegative_series(series)

    # 첫 시점은 이전 관측값이 없으므로 최초 실측값으로 초기화한다.
    fitted = [values[0]]
    rolling_sum = values[0]

    for index in range(1, len(values)):
        count = min(index, window)
        fitted.append(max(0.0, rolling_sum / count))

        # 다음 시점의 예측에 사용할 이동 구간을 갱신한다.
        rolling_sum += values[index]
        if index >= window:
            rolling_sum -= values[index - window]

    return fitted


def simple_exponential_smoothing(
    series: list[float],
    alpha: float = 0.3,
) -> tuple[list[float], float]:
    """단순지수평활법의 시점별 적합값과 다음 한 기간 예측값을 반환한다."""
    if not series:
        return [], 0.0

    alpha = _clamp_alpha(alpha)
    values = _nonnegative_series(series)
    level = values[0]
    fitted = [level]

    for value in values[1:]:
        # 현재 실측값을 반영하기 전의 수준이 현재 시점 예측값이다.
        fitted.append(level)
        level = alpha * value + (1.0 - alpha) * level

    return fitted, max(0.0, level)


def holts_linear(
    series: list[float],
    alpha: float = 0.3,
    beta: float = 0.1,
) -> tuple[list[float], float, float]:
    """홀트 선형 추세법의 적합값과 최종 수준 및 추세를 반환한다."""
    if not series:
        return [], 0.0, 0.0

    alpha = _clamp_alpha(alpha)
    beta = _clamp_alpha(beta)
    values = _nonnegative_series(series)

    level = values[0]
    trend = values[1] - values[0] if len(values) >= 2 else 0.0
    fitted = [level]

    for value in values[1:]:
        previous_level = level
        prediction = previous_level + trend

        # 하락 추세는 유지하되 실제 수요 예측값은 음수가 되지 않게 한다.
        fitted.append(max(0.0, prediction))

        level = alpha * value + (1.0 - alpha) * prediction
        trend = (
            beta * (level - previous_level)
            + (1.0 - beta) * trend
        )

    return fitted, level, trend


def seasonal_factors(
    series: list[float],
    period: int = 7,
) -> list[float]:
    """주기별 평균 수요의 상대 비율을 평균 1인 계절지수로 반환한다."""
    period = max(1, int(period))
    neutral = [1.0] * period

    # 두 주기 미만의 관측값으로는 계절성을 추정하지 않는다.
    if len(series) < 2 * period:
        return neutral

    values = _nonnegative_series(series)
    overall_mean = statistics.fmean(values)

    if overall_mean <= 0.0:
        return neutral

    factors = []
    for offset in range(period):
        observations = values[offset::period]
        group_mean = statistics.fmean(observations)
        factors.append(group_mean / overall_mean)

    # 마지막 주기가 불완전해도 계절지수의 산술평균을 1로 맞춘다.
    factor_mean = statistics.fmean(factors)
    if factor_mean <= 0.0:
        return neutral

    return [factor / factor_mean for factor in factors]


def seasonal_exponential_smoothing(
    series: list[float],
    period: int = 7,
    alpha: float = 0.3,
) -> tuple[list[float], float]:
    """탈계절화한 수요에 단순지수평활을 적용하고 계절성을 복원한다."""
    if not series:
        return [], 0.0

    period = max(1, int(period))
    values = _nonnegative_series(series)
    factors = seasonal_factors(values, period)
    adjusted = _deseasonalize(values, factors)

    ses_fitted, ses_next = simple_exponential_smoothing(adjusted, alpha)

    fitted = [
        max(0.0, prediction * factors[index % period])
        for index, prediction in enumerate(ses_fitted)
    ]

    next_factor = factors[len(values) % period]
    one_step = max(0.0, ses_next * next_factor)

    return fitted, one_step


def croston(series: list[float], alpha: float = 0.1) -> float:
    """크로스턴 방법으로 간헐 수요의 기간당 평균 수요율을 추정한다."""
    alpha = _clamp_alpha(alpha)
    values = _nonnegative_series(series)

    demand_size = 0.0
    demand_interval = 0.0
    previous_index = None

    for index, value in enumerate(values):
        if value <= 0.0:
            continue

        if previous_index is None:
            # 최초 수요 발생일까지의 관측 기간을 초기 간격으로 사용한다.
            demand_size = value
            demand_interval = float(index + 1)
        else:
            interval = index - previous_index
            demand_size += alpha * (value - demand_size)
            demand_interval += alpha * (interval - demand_interval)

        previous_index = index

    if demand_interval <= 0.0:
        return 0.0

    return max(0.0, demand_size / demand_interval)


def choose_alpha(series: list[float]) -> float:
    """한 기간 앞 예측의 오차제곱합을 최소화하는 평활 계수를 선택한다."""
    if len(series) < 2:
        return 0.3

    values = _nonnegative_series(series)
    if min(values) == max(values):
        return 0.3

    best_alpha = 0.3
    best_sse = math.inf

    # 정수 인덱스를 사용하여 반복 덧셈에 따른 부동소수점 오차를 피한다.
    for step in range(1, 20):
        alpha = step / 20.0
        level = values[0]
        sse = 0.0

        # 초기값은 오차 계산에서 제외한다.
        for value in values[1:]:
            error = value - level
            sse += error * error
            level = alpha * value + (1.0 - alpha) * level

        if sse < best_sse:
            best_sse = sse
            best_alpha = alpha

    return best_alpha


def fit_series(
    series: list[float],
    method: str = "auto",
    period: int = 7,
) -> dict:
    """수요 시계열에 예측 모형을 적합하고 잔차 통계량을 반환한다."""
    values = _nonnegative_series(series)
    size = len(values)
    period = max(1, int(period))
    method = str(method).strip().lower()

    if method not in FORECAST_METHODS:
        method = "auto"

    result = {
        "method": "ZERO",
        "alpha": None,
        "beta": None,
        "fitted": [0.0] * size,
        "sigma": 0.0,
        "mae": 0.0,
        "mape": None,
        "seasonality": None,
        "level": None,
        "trend": None,
    }

    if not values or not any(values):
        return result

    # 이력이 짧은 상품은 복잡한 모형 대신 이동평균을 사용한다.
    if method == "auto" and size < 14:
        method = "ma"

    candidates = []
    alpha = choose_alpha(values) if method != "ma" else None

    # 동일한 오차에서는 먼저 등록한 단순지수평활 모형을 우선한다.
    if method in ("auto", "ses"):
        fitted, level = simple_exponential_smoothing(values, alpha)
        candidates.append({
            "method": "SES",
            "alpha": alpha,
            "fitted": fitted,
            "level": level,
        })

    if method == "ma" or (method == "auto" and size >= 7):
        window = min(7, size)
        fitted = moving_average(values, window)
        candidates.append({
            "method": "MA",
            "fitted": fitted,
            "level": statistics.fmean(values[-window:]),
        })

    # 자동 선택에서는 최소 세 주기의 관측값을 확보한 뒤 비교한다.
    if method == "seasonal" or (
        method == "auto" and size >= max(21, 3 * period)
    ):
        factors = seasonal_factors(values, period)
        adjusted = _deseasonalize(values, factors)
        ses_fitted, level = simple_exponential_smoothing(adjusted, alpha)

        fitted = [
            max(0.0, prediction * factors[index % period])
            for index, prediction in enumerate(ses_fitted)
        ]

        candidates.append({
            "method": "SEASONAL_SES",
            "alpha": alpha,
            "fitted": fitted,
            "seasonality": factors,
            # 미래의 각 주기에 계절지수를 적용할 탈계절화 수준이다.
            "level": level,
        })

    # 짧은 이력의 일시적 변동을 장기 추세로 해석하지 않도록 제한한다.
    if method == "holt" or (method == "auto" and size >= 28):
        beta = 0.1
        fitted, level, trend = holts_linear(values, alpha, beta)
        candidates.append({
            "method": "HOLT",
            "alpha": alpha,
            "beta": beta,
            "fitted": fitted,
            "level": level,
            "trend": trend,
        })

    # 판매가 0인 날이 절반 이상인 간헐 수요는 Croston 수요율 후보를 비교한다.
    if method == "auto":
        zero_ratio = sum(1 for value in values if value <= 0.0) / size
        if zero_ratio >= 0.5:
            rate = croston(values, 0.1)
            candidates.append({
                "method": "CROSTON",
                "alpha": 0.1,
                "fitted": [rate] * size,
                "level": rate,
            })

    # 반올림 전 오차로 모형을 비교하여 선택 정밀도를 유지한다.
    best = min(
        candidates,
        key=lambda candidate: _rmse(values, candidate["fitted"]),
    )
    result.update(best)

    fitted = result["fitted"]
    absolute_errors = [
        abs(actual - predicted)
        for actual, predicted in zip(values, fitted)
    ]

    result["sigma"] = round(_rmse(values, fitted), 3)
    result["mae"] = round(statistics.fmean(absolute_errors), 3)

    # 판매량이 0인 날은 비율 오차의 분모가 될 수 없으므로 제외한다.
    if statistics.fmean(values) > 0.0:
        percentage_errors = [
            error / actual
            for actual, error in zip(values, absolute_errors)
            if actual > 0.0
        ]
        if percentage_errors:
            result["mape"] = round(
                statistics.fmean(percentage_errors) * 100.0,
                2,
            )

    return result


def forecast_series(
    series: list[float],
    horizon: int = 14,
    method: str = "auto",
    period: int = 7,
    service_level: float = 0.95,
) -> dict:
    """선택한 모형으로 미래 수요와 기간별 예측 신뢰구간을 계산한다."""
    horizon = max(0, int(horizon))
    period = max(1, int(period))
    values = _nonnegative_series(series)
    fitted_result = fit_series(values, method, period)

    selected = fitted_result["method"]
    level = fitted_result["level"]
    trend = fitted_result["trend"]
    factors = fitted_result["seasonality"]
    sigma = fitted_result["sigma"]
    z = z_value(service_level)

    if selected == "MA":
        window = min(7, len(values))
        average = statistics.fmean(values[-window:]) if window else 0.0
        predictions = [average] * horizon

    elif selected == "SES":
        predictions = [level] * horizon

    elif selected == "HOLT":
        predictions = [
            level + trend * step
            for step in range(1, horizon + 1)
        ]

    elif selected == "SEASONAL_SES":
        predictions = [
            level * factors[(len(values) + index) % period]
            for index in range(horizon)
        ]

    elif selected == "CROSTON":
        rate = croston(values, fitted_result["alpha"] or 0.1)
        predictions = [rate] * horizon

    else:
        predictions = [0.0] * horizon

    forecast = [
        round(max(0.0, float(value)), 3)
        for value in predictions
    ]
    total = round(sum(forecast), 2)
    avg_daily = round(total / horizon, 2) if horizon else 0.0

    ci_lower = []
    ci_upper = []

    # 예측 시점이 멀어질수록 오차 범위를 기간의 제곱근에 비례해 넓힌다.
    for step, prediction in enumerate(forecast, start=1):
        half = z * sigma * math.sqrt(step)
        ci_lower.append(max(0.0, round(prediction - half, 3)))
        ci_upper.append(round(prediction + half, 3))

    return {
        "method": selected,
        "horizon": horizon,
        "forecast": forecast,
        "total": total,
        "avg_daily": avg_daily,
        "sigma": sigma,
        "mae": fitted_result["mae"],
        "mape": fitted_result["mape"],
        "alpha": fitted_result["alpha"],
        "beta": fitted_result["beta"],
        "seasonality": factors,
        "z": z,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
        "history_tail": [float(value) for value in series[-30:]],
        "fitted": fitted_result["fitted"],
    }


def expected_stockout(
    on_hand: int,
    on_order: int,
    forecast: list[float],
    start_date: str | None = None,
) -> dict:
    """누적 예측 수요가 재고위치를 초과하는 최초 날짜를 계산한다."""
    inventory_position = max(0, on_hand) + max(0, on_order)
    values = _nonnegative_series(forecast)

    stockout_day = None
    stockout_date = None
    days_of_supply = None

    if start_date is None:
        start_date = datetime.date.today().isoformat()

    if values:
        avg_daily = sum(values) / len(values)

        if avg_daily > 0.0:
            days_of_supply = round(inventory_position / avg_daily, 1)
            cumulative_demand = 0.0

            for day, demand in enumerate(values, start=1):
                cumulative_demand += demand

                # 재고와 수요가 정확히 같으면 해당 일자의 수요는 충족된다.
                if cumulative_demand > inventory_position:
                    stockout_day = day
                    base_date = datetime.date.fromisoformat(start_date)
                    stockout_date = (
                        base_date + datetime.timedelta(days=day - 1)
                    ).isoformat()
                    break

    return {
        "stockout_day": stockout_day,
        "stockout_date": stockout_date,
        "days_of_supply": days_of_supply,
        "within_horizon": stockout_day is not None,
    }

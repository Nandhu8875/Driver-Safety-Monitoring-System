/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Driver Safety Monitoring System — STM32 Blue Pill
  *                   FIXED: g_current_pwm tracking + accurate STATUS report
  ******************************************************************************
  */
/* USER CODE END Header */

/* Includes ------------------------------------------------------------------*/
#include "main.h"
#include "adc.h"
#include "i2c.h"
#include "tim.h"
#include "usart.h"
#include "gpio.h"

/* USER CODE BEGIN Includes */
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
/* USER CODE END Includes */

/* USER CODE BEGIN PTD */
typedef enum {
    RISK_NORMAL   = 0,
    RISK_ALERT    = 1,
    RISK_HIGH     = 2,
    RISK_CRITICAL = 3
} RiskLevel;
/* USER CODE END PTD */

/* USER CODE BEGIN PD */
#define OLED_ADDR       0x3C
#define OLED_I2C_ADDR  (OLED_ADDR << 1)
#define PWM_MAX         1000   /* = 100 km/h equivalent */
#define PWM_ALERT        600   /* = 60  km/h */
#define PWM_INSTAB       840   /* = 84  km/h */
#define PWM_HIGH         300   /* = 30  km/h */
#define PWM_STOP           0
#define BAC_THRESHOLD   1860
/* USER CODE END PD */

/* USER CODE BEGIN PV */
static RiskLevel g_risk         = RISK_NORMAL;
static uint32_t  g_adc_val      = 0;
static char      g_uart_rx_buf[64];
static uint8_t   g_uart_rx_idx  = 0;
static uint8_t   g_uart_byte    = 0;
static uint8_t   g_password_fail = 0;
static uint8_t   g_instability   = 0;
static uint32_t  g_instab_tick   = 0;

/* ★ Track the live PWM so STATUS reports the real value */
static uint16_t  g_current_pwm   = PWM_MAX;

/* ★ Python-commanded persistent speed cap
   Set by CMD:PASS_FAIL / CMD:INSTABILITY / CMD:SPEED_LIMIT
   Cleared only by CMD:ENGINE_OK
   Survives the 500ms Evaluate_Risk() re-runs in while(1) */
static uint16_t  g_py_speed_cap  = PWM_MAX;  /* PWM_MAX = no cap */
static uint8_t   g_blocked       = 0;         /* emergency stop flag */
/* USER CODE END PV */

void SystemClock_Config(void);

/* USER CODE BEGIN PFP */
void Motor_SetSpeed(uint16_t pwm_val);
void Motor_Forward(void);
void Motor_Stop(void);
void Buzzer_Set(uint8_t state);
void Apply_RiskLevel(RiskLevel risk);
void Parse_UART_Command(char *cmd);
void Send_Status_UART(void);
uint32_t Read_ADC_BAC(void);
RiskLevel Evaluate_Risk(void);
void OLED_Init(void);
void OLED_Clear(void);
void OLED_Print(uint8_t row, const char *text);
static void OLED_SendCmd(uint8_t cmd);
static void OLED_SendData(uint8_t *data, uint16_t len);
/* USER CODE END PFP */

/* USER CODE BEGIN 0 */
static const uint8_t font5x7[][5] = {
    {0x00,0x00,0x00,0x00,0x00},{0x00,0x00,0x5F,0x00,0x00},
    {0x00,0x07,0x00,0x07,0x00},{0x14,0x7F,0x14,0x7F,0x14},
    {0x24,0x2A,0x7F,0x2A,0x12},{0x23,0x13,0x08,0x64,0x62},
    {0x36,0x49,0x55,0x22,0x50},{0x00,0x05,0x03,0x00,0x00},
    {0x00,0x1C,0x22,0x41,0x00},{0x00,0x41,0x22,0x1C,0x00},
    {0x08,0x2A,0x1C,0x2A,0x08},{0x08,0x08,0x3E,0x08,0x08},
    {0x00,0x50,0x30,0x00,0x00},{0x08,0x08,0x08,0x08,0x08},
    {0x00,0x60,0x60,0x00,0x00},{0x20,0x10,0x08,0x04,0x02},
    {0x3E,0x51,0x49,0x45,0x3E},{0x00,0x42,0x7F,0x40,0x00},
    {0x42,0x61,0x51,0x49,0x46},{0x21,0x41,0x45,0x4B,0x31},
    {0x18,0x14,0x12,0x7F,0x10},{0x27,0x45,0x45,0x45,0x39},
    {0x3C,0x4A,0x49,0x49,0x30},{0x01,0x71,0x09,0x05,0x03},
    {0x36,0x49,0x49,0x49,0x36},{0x06,0x49,0x49,0x29,0x1E},
    {0x00,0x36,0x36,0x00,0x00},{0x00,0x56,0x36,0x00,0x00},
    {0x00,0x08,0x14,0x22,0x41},{0x14,0x14,0x14,0x14,0x14},
    {0x41,0x22,0x14,0x08,0x00},{0x02,0x01,0x51,0x09,0x06},
    {0x32,0x49,0x79,0x41,0x3E},{0x7E,0x11,0x11,0x11,0x7E},
    {0x7F,0x49,0x49,0x49,0x36},{0x3E,0x41,0x41,0x41,0x22},
    {0x7F,0x41,0x41,0x22,0x1C},{0x7F,0x49,0x49,0x49,0x41},
    {0x7F,0x09,0x09,0x09,0x01},{0x3E,0x41,0x49,0x49,0x7A},
    {0x7F,0x08,0x08,0x08,0x7F},{0x00,0x41,0x7F,0x41,0x00},
    {0x20,0x40,0x41,0x3F,0x01},{0x7F,0x08,0x14,0x22,0x41},
    {0x7F,0x40,0x40,0x40,0x40},{0x7F,0x02,0x04,0x02,0x7F},
    {0x7F,0x04,0x08,0x10,0x7F},{0x3E,0x41,0x41,0x41,0x3E},
    {0x7F,0x09,0x09,0x09,0x06},{0x3E,0x41,0x51,0x21,0x5E},
    {0x7F,0x09,0x19,0x29,0x46},{0x46,0x49,0x49,0x49,0x31},
    {0x01,0x01,0x7F,0x01,0x01},{0x3F,0x40,0x40,0x40,0x3F},
    {0x1F,0x20,0x40,0x20,0x1F},{0x3F,0x40,0x38,0x40,0x3F},
    {0x63,0x14,0x08,0x14,0x63},{0x07,0x08,0x70,0x08,0x07},
    {0x61,0x51,0x49,0x45,0x43},
};

static void OLED_SendCmd(uint8_t cmd) {
    uint8_t buf[2] = {0x00, cmd};
    HAL_I2C_Master_Transmit(&hi2c1, OLED_I2C_ADDR, buf, 2, 10);
}

static void OLED_SendData(uint8_t *data, uint16_t len) {
    uint8_t buf[129];
    buf[0] = 0x40;
    memcpy(buf + 1, data, len);
    HAL_I2C_Master_Transmit(&hi2c1, OLED_I2C_ADDR, buf, len + 1, 50);
}

void OLED_Init(void) {
    static const uint8_t cmds[] = {
        0xAE,0x20,0x10,0xB0,0xC8,0x00,0x10,
        0x40,0x81,0xFF,0xA1,0xA6,0xA8,0x3F,
        0xA4,0xD3,0x00,0xD5,0xF0,0xD9,0x22,
        0xDA,0x12,0xDB,0x20,0x8D,0x14,0xAF
    };
    HAL_Delay(100);
    for (uint8_t i = 0; i < sizeof(cmds); i++) OLED_SendCmd(cmds[i]);
}

void OLED_Clear(void) {
    uint8_t blank[128] = {0};
    for (uint8_t page = 0; page < 8; page++) {
        OLED_SendCmd(0xB0 + page);
        OLED_SendCmd(0x00);
        OLED_SendCmd(0x10);
        OLED_SendData(blank, 128);
    }
}

void OLED_Print(uint8_t row, const char *text) {
    OLED_SendCmd(0xB0 + row);
    OLED_SendCmd(0x00);
    OLED_SendCmd(0x10);
    while (*text) {
        uint8_t c = (uint8_t)*text++;
        uint8_t glyph[6] = {0};
        if (c >= 32 && c <= 90) memcpy(glyph, font5x7[c - 32], 5);
        OLED_SendData(glyph, 6);
    }
}

/* ★ FIX: save actual PWM so STATUS can report it correctly */
void Motor_SetSpeed(uint16_t pwm_val) {
    if (pwm_val > PWM_MAX) pwm_val = PWM_MAX;
    g_current_pwm = pwm_val;                          /* ★ track current PWM */
    __HAL_TIM_SET_COMPARE(&htim1, TIM_CHANNEL_1, pwm_val);
}

void Motor_Forward(void) {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_1, GPIO_PIN_RESET);
}

void Motor_Stop(void) {
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_1, GPIO_PIN_RESET);
    g_current_pwm = 0;                                /* ★ track stop */
}

void Buzzer_Set(uint8_t state) {
    HAL_GPIO_WritePin(GPIOA, GPIO_PIN_9, state ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

uint32_t Read_ADC_BAC(void) {
    HAL_ADC_Start(&hadc1);
    if (HAL_ADC_PollForConversion(&hadc1, 10) == HAL_OK)
        return HAL_ADC_GetValue(&hadc1);
    return 0;
}

RiskLevel Evaluate_Risk(void) {
    if (g_adc_val >= BAC_THRESHOLD) return RISK_CRITICAL;
    if (g_password_fail)            return RISK_ALERT;
    if (g_instability)              return RISK_ALERT;
    return RISK_NORMAL;
}

void Apply_RiskLevel(RiskLevel risk) {
    char oled_spd[21];
    uint16_t pwm = PWM_MAX;

    switch (risk) {
        case RISK_NORMAL:
            pwm = PWM_MAX;
            Buzzer_Set(0);
            OLED_Print(1, "STATUS: NORMAL ");
            OLED_Print(2, "SPEED : FREE   ");
            break;

        case RISK_ALERT:
            /* Strictest constraint wins:
               instability alone  → 84 km/h (PWM 840)
               password fail      → 60 km/h (PWM 600)
               both               → 60 km/h (PWM 600, min) */
            if (g_password_fail)
                pwm = PWM_ALERT;        /* 60 km/h */
            else if (g_instability)
                pwm = PWM_INSTAB;       /* 84 km/h */
            else
                pwm = PWM_ALERT;
            Buzzer_Set(0);
            snprintf(oled_spd, sizeof(oled_spd), "SPEED:%3u KM/H  ",
                     (unsigned)(pwm / 10));
            OLED_Print(1, "STATUS: ALERT  ");
            OLED_Print(2, oled_spd);
            break;

        case RISK_HIGH:
            pwm = PWM_HIGH;
            Buzzer_Set(1);
            OLED_Print(1, "STATUS: HIGH   ");
            OLED_Print(2, "SPEED : 30 KM/H");
            break;

        case RISK_CRITICAL:
            Motor_Stop();
            Motor_SetSpeed(0);
            Buzzer_Set(1);
            OLED_Print(1, "STATUS: CRITICAL");
            OLED_Print(2, "SPEED : BLOCKED ");
            return;   /* motor already handled */
    }

    Motor_Forward();
    Motor_SetSpeed(pwm);

    snprintf(oled_spd, sizeof(oled_spd), "BAC ADC: %4lu", (unsigned long)g_adc_val);
    OLED_Print(3, oled_spd);
}

/* ★ FIX: report g_current_pwm (real value) instead of hard-coded strings */
void Send_Status_UART(void) {
    char buf[80];
    const char *rs[] = {"NORMAL","ALERT","HIGH","CRITICAL"};
    snprintf(buf, sizeof(buf),
             "STATUS:BAC=%lu,RISK=%s,PWM=%u\r\n",
             (unsigned long)g_adc_val,
             rs[g_risk],
             (unsigned)g_current_pwm);      /* ★ real PWM */
    HAL_UART_Transmit(&huart2, (uint8_t *)buf, strlen(buf), 100);
}

/* ★ FIXED Parse_UART_Command:
   PASS_FAIL and INSTABILITY set STM32 state flags (persistent across loop)
   SPEED_LIMIT also saves g_py_speed_cap so Apply_RiskLevel cannot override it
   ENGINE_OK clears ALL flags + cap → full speed restored */
void Parse_UART_Command(char *cmd) {
    if      (strncmp(cmd, "CMD:ENGINE_OK",   13) == 0) {
        g_password_fail  = 0;
        g_instability    = 0;
        g_blocked        = 0;
        g_py_speed_cap   = PWM_MAX;   /* lift Python cap */
        g_risk = RISK_NORMAL;
        Apply_RiskLevel(RISK_NORMAL);
    }
    else if (strncmp(cmd, "CMD:BLOCK",        9) == 0) {
        g_blocked        = 1;
        g_py_speed_cap   = 0;
        g_risk = RISK_CRITICAL;
        Apply_RiskLevel(RISK_CRITICAL);
    }
    else if (strncmp(cmd, "CMD:PASS_FAIL",   13) == 0) {
        g_password_fail  = 1;
        g_py_speed_cap   = PWM_ALERT;  /* 600 = 60 km/h persistent */
        g_risk = RISK_ALERT;
        Apply_RiskLevel(RISK_ALERT);
    }
    else if (strncmp(cmd, "CMD:INSTABILITY", 15) == 0) {
        g_instability    = 1;
        g_instab_tick    = HAL_GetTick();
        /* Only cap at 84 if no stricter password cap already active */
        if (g_py_speed_cap > PWM_INSTAB)
            g_py_speed_cap = PWM_INSTAB;  /* 840 = 84 km/h persistent */
        g_risk = RISK_ALERT;
        Apply_RiskLevel(RISK_ALERT);
    }
    else if (strncmp(cmd, "CMD:SPEED_LIMIT:", 16) == 0) {
        int kmh = atoi(cmd + 16);
        if (kmh <= 0) {
            g_blocked      = 1;
            g_py_speed_cap = 0;
            Motor_Stop();
        } else {
            /* km/h x 10 = PWM  (100 km/h = 1000 PWM) */
            uint16_t cap = (uint16_t)(kmh * 10);
            if (cap > PWM_MAX) cap = PWM_MAX;
            g_py_speed_cap = cap;   /* ★ persists across loop iterations */
            Motor_Forward();
            Motor_SetSpeed(cap);
        }
    }
}
/* USER CODE END 0 */

int main(void)
{
  /* USER CODE BEGIN 1 */
  /* USER CODE END 1 */
  HAL_Init();
  /* USER CODE BEGIN Init */
  /* USER CODE END Init */
  SystemClock_Config();
  /* USER CODE BEGIN SysInit */
  /* USER CODE END SysInit */
  MX_GPIO_Init();
  MX_ADC1_Init();
  MX_I2C1_Init();
  MX_TIM1_Init();
  MX_USART2_UART_Init();
  /* USER CODE BEGIN 2 */
  HAL_TIM_PWM_Start(&htim1, TIM_CHANNEL_1);
  Motor_Forward();
  Motor_SetSpeed(PWM_MAX);  /* start at full speed */
  OLED_Init();
  OLED_Clear();
  OLED_Print(0, "DRIVER SAFETY SYS");
  OLED_Print(1, "STATUS: NORMAL   ");
  HAL_UART_Receive_IT(&huart2, &g_uart_byte, 1);
  uint32_t last_adc_tick    = 0;
  uint32_t last_status_tick = 0;
  /* USER CODE END 2 */

  /* USER CODE BEGIN WHILE */
  while (1)
  {
    uint32_t now = HAL_GetTick();

    /* ADC + risk eval every 500 ms */
    if (now - last_adc_tick >= 500) {
        last_adc_tick = now;
        g_adc_val     = Read_ADC_BAC();
        g_risk        = Evaluate_Risk();
        Apply_RiskLevel(g_risk);

        /* ★ KEY FIX: Re-enforce the Python speed cap AFTER Apply_RiskLevel.
           This prevents the 500ms loop from overriding a Python restriction.
           g_py_speed_cap is only lifted by CMD:ENGINE_OK from Python. */
        if (g_blocked) {
            Motor_Stop();
        } else if (g_current_pwm > g_py_speed_cap) {
            Motor_Forward();
            Motor_SetSpeed(g_py_speed_cap);
        }
    }

    /* Send status to Python every 1 s */
    if (now - last_status_tick >= 1000) {
        last_status_tick = now;
        Send_Status_UART();
    }

    /* 3-minute instability recovery window */
    if (g_instability && (now - g_instab_tick >= 180000))
        g_instability = 0;

  /* USER CODE END WHILE */
  /* USER CODE BEGIN 3 */
  }
  /* USER CODE END 3 */
}

void SystemClock_Config(void) {
    RCC_OscInitTypeDef      RCC_OscInitStruct = {0};
    RCC_ClkInitTypeDef      RCC_ClkInitStruct = {0};
    RCC_PeriphCLKInitTypeDef PeriphClkInit    = {0};

    RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSE;
    RCC_OscInitStruct.HSEState       = RCC_HSE_ON;
    RCC_OscInitStruct.HSEPredivValue = RCC_HSE_PREDIV_DIV1;
    RCC_OscInitStruct.HSIState       = RCC_HSI_ON;
    RCC_OscInitStruct.PLL.PLLState   = RCC_PLL_ON;
    RCC_OscInitStruct.PLL.PLLSource  = RCC_PLLSOURCE_HSE;
    RCC_OscInitStruct.PLL.PLLMUL     = RCC_PLL_MUL9;
    if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK) Error_Handler();

    RCC_ClkInitStruct.ClockType      = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK
                                     | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    RCC_ClkInitStruct.SYSCLKSource   = RCC_SYSCLKSOURCE_PLLCLK;
    RCC_ClkInitStruct.AHBCLKDivider  = RCC_SYSCLK_DIV1;
    RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV1;
    RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV1;
    if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_2) != HAL_OK) Error_Handler();

    PeriphClkInit.PeriphClockSelection = RCC_PERIPHCLK_ADC;
    PeriphClkInit.AdcClockSelection    = RCC_ADCPCLK2_DIV2;
    if (HAL_RCCEx_PeriphCLKConfig(&PeriphClkInit) != HAL_OK) Error_Handler();
}

/* USER CODE BEGIN 4 */
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart) {
    if (huart->Instance == USART2) {
        if (g_uart_byte == '\n' || g_uart_byte == '\r') {
            if (g_uart_rx_idx > 0) {
                g_uart_rx_buf[g_uart_rx_idx] = '\0';
                Parse_UART_Command(g_uart_rx_buf);
                g_uart_rx_idx = 0;
            }
        } else if (g_uart_rx_idx < sizeof(g_uart_rx_buf) - 1) {
            g_uart_rx_buf[g_uart_rx_idx++] = g_uart_byte;
        }
        HAL_UART_Receive_IT(&huart2, &g_uart_byte, 1);
    }
}
/* USER CODE END 4 */

void Error_Handler(void) {
    /* USER CODE BEGIN Error_Handler_Debug */
    __disable_irq();
    while (1) {}
    /* USER CODE END Error_Handler_Debug */
}

#ifdef USE_FULL_ASSERT
void assert_failed(uint8_t *file, uint32_t line) {
    /* USER CODE BEGIN 6 */
    /* USER CODE END 6 */
}
#endif

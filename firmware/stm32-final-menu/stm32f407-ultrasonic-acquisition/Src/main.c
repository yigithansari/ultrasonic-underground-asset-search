#include "main.h"

#define DEFAULT_FRAME_RATE_HZ   3U
#define FRAMES_PER_BUTTON_PRESS 25U
#define DEFAULT_SAMPLE_RATE_HZ  200000U
#define SAMPLE_RATE_200K_HZ     200000U
#define SAMPLE_RATE_500K_HZ     500000U
#define SAMPLE_COUNT_200K       1600U
#define SAMPLE_COUNT_500K       4000U
#define ADC_SAMPLE_COUNT_MAX    SAMPLE_COUNT_500K
#define BURST_FREQUENCY_HZ      40000U
#define BURST_ACTIVE_CYCLES     8U
#define BURST_DAMP_CYCLES       2U
#define USB_TX_TIMEOUT_MS       50U
/* Keep this 0 until PE9 is verified with a scope and the transmitter driver input is confirmed safe. */
#define ENABLE_TRANSMIT_OUTPUT  1U

#define FRAME_MAGIC_0           'U'
#define FRAME_MAGIC_1           'S'
#define FRAME_MAGIC_2           'N'
#define FRAME_MAGIC_3           'D'

#define LED_PORT                GPIOD
#define LED_HEARTBEAT_PIN       GPIO_PIN_12
#define LED_USB_CONFIGURED_PIN  GPIO_PIN_13
#define LED_ADC_TIMEOUT_PIN     GPIO_PIN_14
#define LED_USB_TX_OK_PIN       GPIO_PIN_15
#define USER_BUTTON_PORT        GPIOA
#define USER_BUTTON_PIN         GPIO_PIN_0

ADC_HandleTypeDef hadc1;
DMA_HandleTypeDef hdma_adc1;
TIM_HandleTypeDef htim2;
USBD_HandleTypeDef USBD_Device;

static uint16_t adc_buffer[ADC_SAMPLE_COUNT_MAX];
static uint8_t usb_frame[16U + (ADC_SAMPLE_COUNT_MAX * 2U)];
static volatile uint8_t capture_done = 0U;
static uint32_t frame_counter = 0U;
static uint32_t current_frame_rate_hz = DEFAULT_FRAME_RATE_HZ;
static uint32_t current_sample_rate_hz = DEFAULT_SAMPLE_RATE_HZ;
static uint16_t current_sample_count = SAMPLE_COUNT_200K;

static void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_DMA_Init(void);
static void MX_ADC1_Init(void);
static void MX_TIM2_Init(void);
static void MX_TIM1_Burst_Init(void);
static void MX_USB_DEVICE_Init(void);
static void ultrasonic_burst_pe9(void);
static void pe9_set_tim1_af(void);
static void pe9_set_gpio_low(void);
static void tim1_generate_burst_cycles(uint32_t cycles, uint8_t inverted);
static void arm_adc_capture(void);
static void trigger_adc_capture(void);
static void pack_and_send_frame(void);
static void fill_timeout_frame(void);
static void capture_and_send_frame(uint8_t pretrigger);
static uint8_t button_pressed_event(void);
static uint32_t current_frame_period_ms(void);
static uint32_t tim2_period_for_sample_rate(uint32_t sample_rate_hz);
static void update_tim2_sample_rate(uint32_t sample_rate_hz);
static uint8_t apply_settings_command(uint8_t command);

int main(void)
{
  HAL_Init();
  SystemClock_Config();

  MX_GPIO_Init();
  MX_DMA_Init();
  MX_ADC1_Init();
  MX_TIM2_Init();
  MX_TIM1_Burst_Init();
  MX_USB_DEVICE_Init();

  uint8_t continuous_mode = 0U;

  while (1)
  {
    uint8_t command_request = CDC_ConsumeCommandRequest();

    HAL_GPIO_WritePin(LED_PORT, LED_USB_CONFIGURED_PIN,
                      (USBD_Device.dev_state == USBD_STATE_CONFIGURED) ? GPIO_PIN_SET : GPIO_PIN_RESET);

    if (apply_settings_command(command_request) != 0U)
    {
      command_request = 0U;
    }

    if ((command_request == 'c') || (command_request == 'C'))
    {
      continuous_mode = 1U;
      command_request = 0U;
    }
    else if ((command_request == 'b') || (command_request == 'B'))
    {
      continuous_mode = 0U;
      command_request = 0U;
    }

    if ((continuous_mode == 0U) && (button_pressed_event() != 0U))
    {
      command_request = 's';
    }

    if (continuous_mode != 0U)
    {
      uint32_t frame_start_tick = HAL_GetTick();
      capture_and_send_frame(0U);

      while ((HAL_GetTick() - frame_start_tick) < current_frame_period_ms())
      {
        uint8_t wait_command = CDC_ConsumeCommandRequest();
        if (apply_settings_command(wait_command) != 0U)
        {
          wait_command = 0U;
        }

        if ((wait_command == 'b') || (wait_command == 'B'))
        {
          continuous_mode = 0U;
          break;
        }
        else if ((wait_command == 's') || (wait_command == 'S') ||
                 (wait_command == 'p') || (wait_command == 'P'))
        {
          continuous_mode = 0U;
          command_request = wait_command;
          break;
        }

        HAL_GPIO_WritePin(LED_PORT, LED_USB_CONFIGURED_PIN,
                          (USBD_Device.dev_state == USBD_STATE_CONFIGURED) ? GPIO_PIN_SET : GPIO_PIN_RESET);
      }
    }

    if ((continuous_mode == 0U) && (command_request != 0U))
    {
      uint8_t pretrigger = ((command_request == 'p') || (command_request == 'P')) ? 1U : 0U;

      for (uint32_t i = 0; i < FRAMES_PER_BUTTON_PRESS; i++)
      {
        uint32_t frame_start_tick = HAL_GetTick();
        capture_and_send_frame(pretrigger);

        while ((HAL_GetTick() - frame_start_tick) < current_frame_period_ms())
        {
          uint8_t wait_command = CDC_ConsumeCommandRequest();
          (void)apply_settings_command(wait_command);
          HAL_GPIO_WritePin(LED_PORT, LED_USB_CONFIGURED_PIN,
                            (USBD_Device.dev_state == USBD_STATE_CONFIGURED) ? GPIO_PIN_SET : GPIO_PIN_RESET);
        }
      }
    }
  }
}

static uint32_t current_frame_period_ms(void)
{
  if (current_frame_rate_hz == 0U)
  {
    current_frame_rate_hz = DEFAULT_FRAME_RATE_HZ;
  }

  return 1000U / current_frame_rate_hz;
}

static uint8_t apply_settings_command(uint8_t command)
{
  if (command == '2')
  {
    current_frame_rate_hz = 2U;
    return 1U;
  }
  if (command == '3')
  {
    current_frame_rate_hz = 3U;
    return 1U;
  }
  if (command == '5')
  {
    current_frame_rate_hz = 5U;
    return 1U;
  }
  if ((command == 'l') || (command == 'L'))
  {
    current_sample_rate_hz = SAMPLE_RATE_200K_HZ;
    current_sample_count = SAMPLE_COUNT_200K;
    update_tim2_sample_rate(current_sample_rate_hz);
    return 1U;
  }
  if ((command == 'h') || (command == 'H'))
  {
    current_sample_rate_hz = SAMPLE_RATE_500K_HZ;
    current_sample_count = SAMPLE_COUNT_500K;
    update_tim2_sample_rate(current_sample_rate_hz);
    return 1U;
  }

  return 0U;
}

static void ultrasonic_burst_pe9(void)
{
  uint32_t primask = __get_PRIMASK();

#if (ENABLE_TRANSMIT_OUTPUT == 0U)
  return;
#endif

  __disable_irq();
  tim1_generate_burst_cycles(BURST_ACTIVE_CYCLES, 0U);
  tim1_generate_burst_cycles(BURST_DAMP_CYCLES, 1U);
  pe9_set_gpio_low();
  __set_PRIMASK(primask);
}

static void pe9_set_tim1_af(void)
{
  GPIOE->AFR[1] &= ~(0xFU << 4U);
  GPIOE->AFR[1] |= (GPIO_AF1_TIM1 << 4U);
  GPIOE->MODER &= ~(0x3U << 18U);
  GPIOE->MODER |= (0x2U << 18U);
}

static void pe9_set_gpio_low(void)
{
  TIM1->CCER &= ~TIM_CCER_CC1E;
  GPIOE->MODER &= ~(0x3U << 18U);
  GPIOE->MODER |= (0x1U << 18U);
  GPIOE->BSRR = GPIO_PIN_9 << 16U;
}

static void tim1_generate_burst_cycles(uint32_t cycles, uint8_t inverted)
{
  if (cycles == 0U)
  {
    return;
  }

  pe9_set_tim1_af();

  TIM1->CR1 &= ~TIM_CR1_CEN;
  TIM1->CNT = 0U;
  TIM1->RCR = cycles - 1U;

  if (inverted != 0U)
  {
    TIM1->CCER = TIM_CCER_CC1E | TIM_CCER_CC1P;
  }
  else
  {
    TIM1->CCER = TIM_CCER_CC1E;
  }

  TIM1->EGR = TIM_EGR_UG;
  TIM1->SR = 0U;
  TIM1->BDTR |= TIM_BDTR_MOE;
  TIM1->CR1 |= TIM_CR1_CEN;

  while ((TIM1->SR & TIM_SR_UIF) == 0U)
  {
  }

  TIM1->CR1 &= ~TIM_CR1_CEN;
  TIM1->SR = 0U;
  TIM1->CCER &= ~TIM_CCER_CC1E;
}

static void arm_adc_capture(void)
{
  HAL_TIM_Base_Stop(&htim2);
  __HAL_TIM_SET_COUNTER(&htim2, 0U);
  if (HAL_ADC_Start_DMA(&hadc1, (uint32_t*)adc_buffer, current_sample_count) != HAL_OK)
  {
    Error_Handler();
  }
}

static void trigger_adc_capture(void)
{
  __HAL_TIM_SET_COUNTER(&htim2, 0U);
  if (HAL_TIM_Base_Start(&htim2) != HAL_OK)
  {
    Error_Handler();
  }
}

void HAL_ADC_ConvCpltCallback(ADC_HandleTypeDef *hadc)
{
  if (hadc->Instance == ADC1)
  {
    HAL_TIM_Base_Stop(&htim2);
    HAL_ADC_Stop_DMA(&hadc1);
    capture_done = 1U;
  }
}

static void pack_and_send_frame(void)
{
  uint32_t offset = 0U;
  uint16_t payload_bytes = current_sample_count * 2U;

  usb_frame[offset++] = FRAME_MAGIC_0;
  usb_frame[offset++] = FRAME_MAGIC_1;
  usb_frame[offset++] = FRAME_MAGIC_2;
  usb_frame[offset++] = FRAME_MAGIC_3;

  uint32_t sequence = frame_counter++;
  uint32_t sample_rate = current_sample_rate_hz;
  uint16_t sample_count = current_sample_count;

  usb_frame[offset++] = (uint8_t)(sequence);
  usb_frame[offset++] = (uint8_t)(sequence >> 8);
  usb_frame[offset++] = (uint8_t)(sequence >> 16);
  usb_frame[offset++] = (uint8_t)(sequence >> 24);
  usb_frame[offset++] = (uint8_t)(sample_rate);
  usb_frame[offset++] = (uint8_t)(sample_rate >> 8);
  usb_frame[offset++] = (uint8_t)(sample_rate >> 16);
  usb_frame[offset++] = (uint8_t)(sample_rate >> 24);
  usb_frame[offset++] = (uint8_t)(sample_count);
  usb_frame[offset++] = (uint8_t)(sample_count >> 8);
  usb_frame[offset++] = (uint8_t)(payload_bytes);
  usb_frame[offset++] = (uint8_t)(payload_bytes >> 8);

  for (uint32_t i = 0; i < current_sample_count; i++)
  {
    uint16_t sample = adc_buffer[i] & 0x0FFFU;
    usb_frame[offset++] = (uint8_t)sample;
    usb_frame[offset++] = (uint8_t)(sample >> 8);
  }

  if (CDC_Transmit_Frame(usb_frame, (uint16_t)offset, USB_TX_TIMEOUT_MS) == USBD_OK)
  {
    HAL_GPIO_TogglePin(LED_PORT, LED_USB_TX_OK_PIN);
  }
}

static void fill_timeout_frame(void)
{
  for (uint32_t i = 0; i < current_sample_count; i++)
  {
    adc_buffer[i] = (uint16_t)((i * 4095U) / (current_sample_count - 1U));
  }
}

static void capture_and_send_frame(uint8_t pretrigger)
{
  capture_done = 0U;

  arm_adc_capture();
  if (pretrigger != 0U)
  {
    trigger_adc_capture();
    ultrasonic_burst_pe9();
  }
  else
  {
    ultrasonic_burst_pe9();
    trigger_adc_capture();
  }

  uint32_t timeout = HAL_GetTick() + 20U;
  while ((capture_done == 0U) && ((int32_t)(HAL_GetTick() - timeout) < 0))
  {
  }

  if (capture_done == 0U)
  {
    HAL_TIM_Base_Stop(&htim2);
    HAL_ADC_Stop_DMA(&hadc1);
    fill_timeout_frame();
    HAL_GPIO_WritePin(LED_PORT, LED_ADC_TIMEOUT_PIN, GPIO_PIN_SET);
  }
  else
  {
    HAL_GPIO_WritePin(LED_PORT, LED_ADC_TIMEOUT_PIN, GPIO_PIN_RESET);
  }

  pack_and_send_frame();
  HAL_GPIO_TogglePin(LED_PORT, LED_HEARTBEAT_PIN);
}

static uint8_t button_pressed_event(void)
{
  static GPIO_PinState last_raw_state = GPIO_PIN_RESET;
  static uint32_t last_change_tick = 0U;
  static uint8_t press_latched = 0U;

  GPIO_PinState raw_state = HAL_GPIO_ReadPin(USER_BUTTON_PORT, USER_BUTTON_PIN);
  uint32_t now = HAL_GetTick();

  if (raw_state != last_raw_state)
  {
    last_raw_state = raw_state;
    last_change_tick = now;
  }

  if ((now - last_change_tick) < 40U)
  {
    return 0U;
  }

  if ((raw_state == GPIO_PIN_SET) && (press_latched == 0U))
  {
    press_latched = 1U;
    return 1U;
  }
  else if (raw_state == GPIO_PIN_RESET)
  {
    press_latched = 0U;
  }

  return 0U;
}

static void MX_USB_DEVICE_Init(void)
{
  if (USBD_Init(&USBD_Device, &VCP_Desc, 0U) != USBD_OK)
  {
    Error_Handler();
  }
  if (USBD_RegisterClass(&USBD_Device, &USBD_CDC) != USBD_OK)
  {
    Error_Handler();
  }
  if (USBD_CDC_RegisterInterface(&USBD_Device, &USBD_CDC_fops) != USBD_OK)
  {
    Error_Handler();
  }
  if (USBD_Start(&USBD_Device) != USBD_OK)
  {
    Error_Handler();
  }
}

static void MX_ADC1_Init(void)
{
  ADC_ChannelConfTypeDef sConfig = {0};

  hadc1.Instance = ADC1;
  hadc1.Init.ClockPrescaler = ADC_CLOCK_SYNC_PCLK_DIV4;
  hadc1.Init.Resolution = ADC_RESOLUTION_12B;
  hadc1.Init.ScanConvMode = DISABLE;
  hadc1.Init.ContinuousConvMode = DISABLE;
  hadc1.Init.DiscontinuousConvMode = DISABLE;
  hadc1.Init.ExternalTrigConvEdge = ADC_EXTERNALTRIGCONVEDGE_RISING;
  hadc1.Init.ExternalTrigConv = ADC_EXTERNALTRIGCONV_T2_TRGO;
  hadc1.Init.DataAlign = ADC_DATAALIGN_RIGHT;
  hadc1.Init.NbrOfConversion = 1;
  hadc1.Init.DMAContinuousRequests = ENABLE;
  hadc1.Init.EOCSelection = ADC_EOC_SINGLE_CONV;
  if (HAL_ADC_Init(&hadc1) != HAL_OK)
  {
    Error_Handler();
  }

  sConfig.Channel = ADC_CHANNEL_1;
  sConfig.Rank = 1;
  sConfig.SamplingTime = ADC_SAMPLETIME_15CYCLES;
  if (HAL_ADC_ConfigChannel(&hadc1, &sConfig) != HAL_OK)
  {
    Error_Handler();
  }
}

static void MX_TIM2_Init(void)
{
  TIM_ClockConfigTypeDef sClockSourceConfig = {0};
  TIM_MasterConfigTypeDef sMasterConfig = {0};

  htim2.Instance = TIM2;
  htim2.Init.Prescaler = 0U;
  htim2.Init.CounterMode = TIM_COUNTERMODE_UP;
  htim2.Init.Period = tim2_period_for_sample_rate(current_sample_rate_hz);
  htim2.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
  htim2.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_DISABLE;
  if (HAL_TIM_Base_Init(&htim2) != HAL_OK)
  {
    Error_Handler();
  }
  sClockSourceConfig.ClockSource = TIM_CLOCKSOURCE_INTERNAL;
  if (HAL_TIM_ConfigClockSource(&htim2, &sClockSourceConfig) != HAL_OK)
  {
    Error_Handler();
  }
  sMasterConfig.MasterOutputTrigger = TIM_TRGO_UPDATE;
  sMasterConfig.MasterSlaveMode = TIM_MASTERSLAVEMODE_DISABLE;
  if (HAL_TIMEx_MasterConfigSynchronization(&htim2, &sMasterConfig) != HAL_OK)
  {
    Error_Handler();
  }
}

static uint32_t tim2_period_for_sample_rate(uint32_t sample_rate_hz)
{
  uint32_t tim2_clock_hz = HAL_RCC_GetPCLK1Freq();

  if ((RCC->CFGR & RCC_CFGR_PPRE1) != RCC_CFGR_PPRE1_DIV1)
  {
    tim2_clock_hz *= 2U;
  }

  if (sample_rate_hz == 0U)
  {
    sample_rate_hz = DEFAULT_SAMPLE_RATE_HZ;
  }

  return (tim2_clock_hz / sample_rate_hz) - 1U;
}

static void update_tim2_sample_rate(uint32_t sample_rate_hz)
{
  HAL_TIM_Base_Stop(&htim2);
  __HAL_TIM_SET_COUNTER(&htim2, 0U);
  __HAL_TIM_SET_AUTORELOAD(&htim2, tim2_period_for_sample_rate(sample_rate_hz));
}

static void MX_TIM1_Burst_Init(void)
{
  uint32_t tim1_clock_hz = HAL_RCC_GetPCLK2Freq();
  uint32_t period_ticks;

  __HAL_RCC_TIM1_CLK_ENABLE();

  if ((RCC->CFGR & RCC_CFGR_PPRE2) != RCC_CFGR_PPRE2_DIV1)
  {
    tim1_clock_hz *= 2U;
  }

  period_ticks = tim1_clock_hz / BURST_FREQUENCY_HZ;
  if (period_ticks < 2U)
  {
    Error_Handler();
  }

  TIM1->CR1 = TIM_CR1_OPM | TIM_CR1_ARPE;
  TIM1->CR2 = 0U;
  TIM1->SMCR = 0U;
  TIM1->DIER = 0U;
  TIM1->PSC = 0U;
  TIM1->ARR = period_ticks - 1U;
  TIM1->CCR1 = period_ticks / 2U;
  TIM1->CCMR1 = (6U << TIM_CCMR1_OC1M_Pos) | TIM_CCMR1_OC1PE;
  TIM1->CCER = 0U;
  TIM1->BDTR = TIM_BDTR_MOE;
  TIM1->EGR = TIM_EGR_UG;
  TIM1->SR = 0U;

  pe9_set_gpio_low();
}

static void MX_DMA_Init(void)
{
  __HAL_RCC_DMA2_CLK_ENABLE();

  HAL_NVIC_SetPriority(DMA2_Stream0_IRQn, 5U, 0U);
  HAL_NVIC_EnableIRQ(DMA2_Stream0_IRQn);
}

void HAL_ADC_MspInit(ADC_HandleTypeDef* adcHandle)
{
  GPIO_InitTypeDef GPIO_InitStruct = {0};

  if (adcHandle->Instance == ADC1)
  {
    __HAL_RCC_ADC1_CLK_ENABLE();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_DMA2_CLK_ENABLE();

    GPIO_InitStruct.Pin = GPIO_PIN_1;
    GPIO_InitStruct.Mode = GPIO_MODE_ANALOG;
    GPIO_InitStruct.Pull = GPIO_NOPULL;
    HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

    hdma_adc1.Instance = DMA2_Stream0;
    hdma_adc1.Init.Channel = DMA_CHANNEL_0;
    hdma_adc1.Init.Direction = DMA_PERIPH_TO_MEMORY;
    hdma_adc1.Init.PeriphInc = DMA_PINC_DISABLE;
    hdma_adc1.Init.MemInc = DMA_MINC_ENABLE;
    hdma_adc1.Init.PeriphDataAlignment = DMA_PDATAALIGN_HALFWORD;
    hdma_adc1.Init.MemDataAlignment = DMA_MDATAALIGN_HALFWORD;
    hdma_adc1.Init.Mode = DMA_NORMAL;
    hdma_adc1.Init.Priority = DMA_PRIORITY_HIGH;
    hdma_adc1.Init.FIFOMode = DMA_FIFOMODE_DISABLE;
    if (HAL_DMA_Init(&hdma_adc1) != HAL_OK)
    {
      Error_Handler();
    }

    __HAL_LINKDMA(adcHandle, DMA_Handle, hdma_adc1);
  }
}

void HAL_ADC_MspDeInit(ADC_HandleTypeDef* adcHandle)
{
  if (adcHandle->Instance == ADC1)
  {
    __HAL_RCC_ADC1_CLK_DISABLE();
    HAL_GPIO_DeInit(GPIOA, GPIO_PIN_1);
    HAL_DMA_DeInit(adcHandle->DMA_Handle);
  }
}

void HAL_TIM_Base_MspInit(TIM_HandleTypeDef* timHandle)
{
  if (timHandle->Instance == TIM2)
  {
    __HAL_RCC_TIM2_CLK_ENABLE();
  }
}

void HAL_TIM_Base_MspDeInit(TIM_HandleTypeDef* timHandle)
{
  if (timHandle->Instance == TIM2)
  {
    __HAL_RCC_TIM2_CLK_DISABLE();
  }
}

static void MX_GPIO_Init(void)
{
  GPIO_InitTypeDef GPIO_InitStruct = {0};

  __HAL_RCC_GPIOE_CLK_ENABLE();
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOD_CLK_ENABLE();

  HAL_GPIO_WritePin(GPIOE, GPIO_PIN_9, GPIO_PIN_RESET);
  HAL_GPIO_WritePin(LED_PORT,
                    LED_HEARTBEAT_PIN | LED_USB_CONFIGURED_PIN |
                    LED_ADC_TIMEOUT_PIN | LED_USB_TX_OK_PIN,
                    GPIO_PIN_RESET);

  GPIO_InitStruct.Pin = GPIO_PIN_9;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_VERY_HIGH;
  HAL_GPIO_Init(GPIOE, &GPIO_InitStruct);

  GPIO_InitStruct.Pin = USER_BUTTON_PIN;
  GPIO_InitStruct.Mode = GPIO_MODE_INPUT;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(USER_BUTTON_PORT, &GPIO_InitStruct);

  GPIO_InitStruct.Pin = LED_HEARTBEAT_PIN | LED_USB_CONFIGURED_PIN |
                         LED_ADC_TIMEOUT_PIN | LED_USB_TX_OK_PIN;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(LED_PORT, &GPIO_InitStruct);
}

static void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  __HAL_RCC_PWR_CLK_ENABLE();
  __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE1);

  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSE;
  RCC_OscInitStruct.HSEState = RCC_HSE_ON;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_HSE;
  RCC_OscInitStruct.PLL.PLLM = 8U;
  RCC_OscInitStruct.PLL.PLLN = 336U;
  RCC_OscInitStruct.PLL.PLLP = RCC_PLLP_DIV2;
  RCC_OscInitStruct.PLL.PLLQ = 7U;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
  {
    Error_Handler();
  }

  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK |
                                RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV4;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV2;

  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_5) != HAL_OK)
  {
    Error_Handler();
  }
}

void Error_Handler(void)
{
  __disable_irq();
  while (1)
  {
  }
}

#ifdef USE_FULL_ASSERT
void assert_failed(uint8_t *file, uint32_t line)
{
  (void)file;
  (void)line;
}
#endif

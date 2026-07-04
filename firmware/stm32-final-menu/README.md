\# STM32F407 Ultrasonic Acquisition Firmware



This folder contains the final STM32 firmware used for ultrasonic burst generation, ADC waveform acquisition, and USB CDC communication with the host-side Python viewer.



The firmware was developed for the STM32F407 platform and used together with the custom Sensor Card v2.1 hardware.



\## Main Functions



The firmware performs three main tasks:



\* Generates a 40 kHz ultrasonic burst signal

\* Captures the receiver analog waveform using ADC and DMA

\* Sends captured ADC frames to a host computer over USB CDC



\## Hardware Interface



The firmware interfaces with the custom ultrasonic sensor card through the following main signals:



\* `STM\\\\\\\_PWM`: 40 kHz burst output signal for the transmitter stage

\* `STM\\\\\\\_ADC`: Analog receiver signal connected to the STM32 ADC input

\* `COMP\\\\\\\_OUT`: Optional comparator output from the sensor card

\* `GND`: Common ground reference



\## Burst Generation



The ultrasonic burst is generated using a timer PWM output.



The default burst configuration is:



\* Carrier frequency: 40 kHz

\* Active burst length: 8 cycles

\* Additional damping cycles: 2 cycles



This burst drives the transmitter stage on the Sensor Card v2.1. The transmitter stage then switches the primary side of the matching transformer and generates the high-voltage ultrasonic excitation signal.



\## ADC Acquisition



The receiver waveform is captured using the STM32 ADC with DMA.



Default acquisition parameters:



\* Sampling rate: 200 kS/s

\* Frame length: 1600 samples

\* Frame duration: 8 ms

\* ADC resolution: 12-bit



The captured frame includes the transmitter ringdown region and the following receiver waveform, allowing offline analysis in Python.



\## USB CDC Communication



The firmware sends captured ADC frames to the host computer over USB CDC virtual serial communication.



The host-side Python tools receive these frames and display the signal in real time or as 25-frame measurement batches.



\## Host Commands



The firmware supports simple serial commands from the Python GUI.



Typical command functions include:



\* Start a single measurement

\* Enter continuous acquisition mode

\* Stop continuous acquisition

\* Change acquisition mode or sample rate depending on firmware configuration



\## Project Role



This firmware was used during the final experimental campaign of the graduation project.



It enabled:



\* Water reference measurements

\* Air-coupled hard-surface measurements

\* Controlled soil-depth experiments

\* Outdoor soil measurements

\* Urban surface measurements



\## Notes



This firmware is provided as part of the project archive and portfolio documentation.



It was developed for experimental data acquisition rather than as a polished commercial firmware package. The main goal was to provide reliable burst timing, ADC capture, and USB data transfer for the ultrasonic measurement system.




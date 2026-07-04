\# Hardware Evolution



This document summarizes the hardware development process from Sensor Card v1.1 to Sensor Card v2.1.



The first PCB revision was useful as an early prototype, but several design limitations became visible during bench testing. These limitations led to the second revision, which became the final hardware platform used in the experimental phase of the project.



\## Sensor Card v1.1



Sensor Card v1.1 was the first custom PCB revision of the ultrasonic sensing system.



It included:



\- 40 kHz ultrasonic transmitter and receiver transducer footprints

\- BJT-based transmitter switching stage

\- TL084-based receiver analog front-end

\- Direct wire interface to the STM32 development board

\- Basic transmitter and receiver signal paths



This revision helped verify the general system concept, but it also revealed several practical problems.



\## Main Limitations of v1.1



\### BJT-Based Transmitter Stage



The first transmitter stage used an S8050 NPN BJT to switch the primary side of the matching transformer.



During testing, this solution was found to be limited for the required burst drive. The microcontroller GPIO could not provide strong base drive, and the BJT switching behavior was not ideal at the 40 kHz operating frequency.



The result was a softer switching waveform and reduced transmitter performance.



\### TL084 Receiver Stage



The TL084 operational amplifier was not suitable for the intended single-supply receiver design.



Because the receiver signal was biased around a mid-rail virtual ground, the op-amp needed proper rail-to-rail input and output behavior. The TL084 does not provide this behavior on a 5 V single-supply system, which caused distortion and limited the useful receiver signal range.



\### Mechanical Interface Problems



The first revision used direct wire connections between the sensor card and the STM32 development board.



This made the setup mechanically unreliable during repeated bench and field experiments. A more robust connector-based interface was needed.



\## Sensor Card v2.1



Sensor Card v2.1 was designed as the corrected and improved hardware revision.



Main improvements:



\- Replaced S8050 BJT transmitter switch with MPG30N06 N-channel MOSFET

\- Replaced TL084 receiver op-amp with MCP6024 rail-to-rail op-amp

\- Added LM393 comparator and envelope detector footprint

\- Improved STM32 interface using a connector-based structure

\- Improved transmitter snubbing and damping

\- Added clearer high-voltage warning markings

\- Improved analog biasing around a 1.65 V virtual ground



\## Transmitter Improvement



The v2.1 transmitter uses an MPG30N06 MOSFET to switch the primary side of the K4000004 matching transformer.



This change improved the switching behavior and allowed the circuit to generate a stronger burst waveform across the ultrasonic transmitter transducer.



The final transmitter stage was verified at approximately 120 Vp-p across the transducer terminals during burst operation.



\## Receiver Improvement



The receiver analog front-end was redesigned around the MCP6024 rail-to-rail operational amplifier.



This made the receiver suitable for single-supply operation around a 1.65 V virtual ground reference. The receiver output could then remain inside the STM32 ADC input range while still amplifying the weak ultrasonic signal.



\## Comparator Path



Sensor Card v2.1 also includes an LM393 comparator and envelope detection stage.



This stage was designed as a parallel digital detection path for future real-time threshold-based echo detection. However, it was not populated during the final experimental campaign because the ADC waveform acquisition path was prioritized.



\## Final Hardware Interpretation



The transition from Sensor Card v1.1 to Sensor Card v2.1 represents the main hardware learning process of the project.



The final revision was not only a cleaner PCB, but also a more correct analog and mixed-signal design:



\- Better transmitter drive

\- Better single-supply receiver behavior

\- More reliable STM32 interface

\- More complete signal acquisition architecture



Sensor Card v2.1 became the final bench-verified prototype used for water, air, soil, outdoor, and urban-surface experiments.


\# `README.md`



````markdown

\# Ultrasonic Underground Asset Search System



This repository documents a graduation project focused on investigating the feasibility of using low-cost ultrasonic sensing techniques for underground asset detection.



The system was designed around 40 kHz piezoelectric ultrasonic transducers, a custom transmitter/receiver PCB, STM32F407-based data acquisition, USB CDC communication, and Python-based waveform visualization and analysis tools.



The main objective was to evaluate whether a low-cost ultrasonic platform could detect buried objects such as pipes, cables, or conduits before excavation. The project successfully verified ultrasonic signal generation and acquisition in water and hard-surface reference tests. However, controlled soil experiments showed that 40 kHz ultrasound is not suitable for reliable underground detection beyond a few centimeters under the tested conditions.



\## Project Overview



The system consists of four main parts:



\- Custom ultrasonic sensor card

\- STM32F407 microcontroller firmware

\- Host-side Python acquisition and visualization tools

\- Experimental test setup for water, air, soil, and urban-surface measurements



The final hardware revision is Sensor Card v2.1, which includes a MOSFET-driven transformer transmitter, a rail-to-rail receiver analog front-end, and an optional comparator/envelope detection stage.



\## Main Technical Features



\- 40 kHz ultrasonic burst generation

\- Approximately 120 Vp-p transmitter drive across the piezoelectric transducer

\- MOSFET-switched K4000004 matching transformer transmitter stage

\- MCP6024 rail-to-rail operational amplifier receiver front-end

\- 1.65 V virtual ground reference for single-supply analog operation

\- STM32F407-based ADC acquisition

\- 200 kS/s sampling rate

\- 1600-sample acquisition frames

\- USB CDC virtual serial communication

\- Python GUI for live waveform display, 25-frame batch capture, CSV export, and signal comparison

\- Experimental validation in water, air, soil, and urban-surface conditions



\## System Architecture



The STM32F407 generates a 40 kHz burst signal using a timer PWM output. This signal drives the transmitter stage, where a MOSFET switches the primary side of a matching transformer. The transformer secondary applies a high-voltage burst to the transmitter ultrasonic transducer.



The receiver transducer converts incoming acoustic energy into a small electrical signal. This signal is AC-coupled, biased around a 1.65 V virtual ground, amplified, filtered, and sent to the STM32 ADC. Captured ADC frames are transferred to a host computer over USB CDC and displayed using Python-based viewer tools.



A comparator and envelope detector stage was included in the Sensor Card v2.1 PCB design as a planned digital detection path, but the experimental campaign was performed using the ADC waveform acquisition path.



\## Hardware



The final hardware revision is Sensor Card v2.1.



\### Transmitter Stage



The transmitter stage uses an MPG30N06 N-channel MOSFET and a K4000004 1:10 matching transformer to generate a high-voltage ultrasonic burst. The design target was approximately 120 Vp-p across the transmitter transducer while staying below the maximum drive rating of the selected ultrasonic element.



\### Receiver Analog Front-End



The receiver stage uses an MCP6024 rail-to-rail operational amplifier powered from a 5 V supply. The received ultrasonic signal is biased around a 1.65 V virtual ground so that the AC waveform remains inside the STM32 ADC input range.



The receiver chain was designed to amplify weak echo signals around the 40 kHz operating frequency while rejecting low-frequency drift and high-frequency noise.



\### Hardware Revisions



Two PCB revisions were developed during the project:



\- Sensor Card v1.1: Initial prototype using an S8050 BJT transmitter stage and TL084 receiver stage.

\- Sensor Card v2.1: Revised design using an MPG30N06 MOSFET transmitter, MCP6024 rail-to-rail receiver, improved connector structure, and optional LM393 comparator stage.



The first revision is kept in this repository as part of the design history. The second revision represents the final bench-verified hardware platform.



\## Firmware



The STM32 firmware performs three main tasks:



\- Generates the 40 kHz ultrasonic burst

\- Captures the receiver waveform using ADC and DMA

\- Transfers captured frames to the host computer over USB CDC



The firmware supports single-shot and continuous acquisition workflows. Captured frames are processed by the host-side Python tools.



\## Host-Side Python Tools



The Python tools were developed for waveform visualization, batch capture, CSV export, and measurement comparison.



\- `ultrasonic\_continuous\_viewer.py`: Continuously receives ADC frames from the STM32 over USB CDC and plots the incoming waveform in real time.

\- `ultrasonic\_button\_batch\_viewer.py`: Captures 25 frames on button press, overlays them on the same plot, and waits for the next command.

\- `ultrasonic\_menu\_viewer.py`: Main GUI application with live acquisition, 25-frame batch capture, envelope display, and CSV export using automatic plot scaling.

\- `ultrasonic\_menu\_viewer\_fixed\_axis.py`: Same main GUI workflow as the menu viewer, but displays the signal with a fixed axis scale for easier comparison between measurements.

\- `csv\_25frame\_compare.py`: Loads two 25-frame CSV measurement files and overlays them to compare different test conditions.



\## Experimental Work



The system was tested in several experimental conditions:



\- Water reference tests

\- Air-coupled hard-surface tests

\- Controlled-depth soil tests

\- Outdoor soil tests

\- Urban hard-surface tests



The water and hard-surface air tests confirmed that the transmitter, receiver, STM32 acquisition path, and Python visualization workflow operate correctly.



The soil experiments were the central part of the project. A marble block was buried at controlled depths of 5 cm, 10 cm, 15 cm, and 20 cm. For each depth, multiple acquisition frames were captured and analyzed.



No reproducible time-of-flight echo could be extracted from the soil measurements.



\## Main Result



The main engineering conclusion of this project is that 40 kHz ultrasonic sensing is highly ineffective for low-cost underground object detection in soil under the tested conditions.



Although the system produced strong and interpretable echoes in water and against hard surfaces, soil measurements were dominated by transmitter ringdown, direct coupling, attenuation, scattering, multi-path propagation, and impedance mismatch at the transducer-soil interface.



The negative result is one of the most important outcomes of this project: it shows that the limitation is not only an electronics problem, but a physical limitation of 40 kHz acoustic propagation in granular soil.



\## Repository Structure



```text

ultrasonic-underground-asset-search/

├── README.md

├── thesis/

├── hardware/

│   ├── sensor-card-v1.1/

│   └── sensor-card-v2.1/

├── firmware/

├── software/

│   ├── python-viewers/

│   ├── csv-analysis/

│   └── run-scripts/

├── images/

│   ├── pcb-renders/

│   ├── pcb-photos/

│   ├── test-setup/

│   └── results/

└── docs/

&#x20;   ├── hardware-evolution.md

&#x20;   ├── test-summary.md

&#x20;   └── limitations.md

````



\## Project Status



Completed and archived as a graduation project.



The repository is intended to document the design process, hardware evolution, embedded acquisition workflow, Python measurement tools, and experimental findings of the project.



\## Tools Used



\* Altium Designer

\* STM32CubeMX

\* STM32CubeIDE

\* Python

\* PySerial

\* NumPy

\* Matplotlib

\* Tkinter

\* LTspice



\## Authors



Graduation project developed by:



\* Yiğithan Sarı

\* Nihat Şirin

\* İbrahim Özkan



Department of Electrical and Electronics Engineering

Eskişehir Osmangazi University

June 2026



````



\---



\# `docs/hardware-evolution.md`



```markdown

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

````



\---



\# `docs/test-summary.md`



```markdown

\# Test Summary



This document summarizes the experimental work performed with the ultrasonic underground asset search system.



The tests were designed to answer one main question:



Can a low-cost 40 kHz ultrasonic sensing system detect buried objects in soil?



To answer this, the system was tested in multiple reference and target conditions.



\## Test Categories



The experimental work was divided into the following categories:



\- Preliminary HC-SR04 soil tests

\- Water reference tests

\- Air-coupled hard-surface tests

\- Controlled-depth soil tests

\- Outdoor soil measurements

\- Urban hard-surface measurements



\## Preliminary HC-SR04 Soil Tests



The first experiments were performed using off-the-shelf HC-SR04 ultrasonic modules.



The goal was to understand whether a simple 40 kHz ultrasonic module could transmit usable acoustic energy through soil.



The tests showed that the HC-SR04 module was not suitable for reliable soil measurements. Dry soil caused almost complete signal loss. Wet soil occasionally produced weak responses, but the results were not repeatable.



These results motivated the design of a custom ultrasonic sensor card with stronger transmitter drive, adjustable receiver gain, and access to raw waveform data.



\## Water Reference Tests



Water was used as a positive reference medium because 40 kHz ultrasound propagates well in water.



The custom Sensor Card v2.1 produced strong receiver waveforms in water. The system was able to observe clear signal changes when solid obstacles were placed inside the water container.



These tests confirmed that:



\- The transmitter stage was generating acoustic energy.

\- The receiver stage was functioning.

\- The STM32 ADC acquisition path was working.

\- The Python viewer could display and export captured waveforms.



\## Air-Coupled Hard-Surface Tests



Hard surfaces such as marble, concrete, and brick were used as air-reference targets.



The system produced clear echo-like waveforms from these surfaces. These tests provided another positive control case, showing that the hardware could detect strong reflections in a low-loss or strongly reflective measurement condition.



\## Controlled-Depth Soil Tests



The central experiment used a soil box with a marble block buried at controlled depths.



Tested depths:



\- 5 cm

\- 10 cm

\- 15 cm

\- 20 cm



For each depth, multiple ADC frames were captured and analyzed.



The results showed no reproducible time-of-flight echo from the buried marble block at any tested depth.



The early part of the waveform was dominated by transmitter ringdown and direct coupling. Later parts of the waveform contained low-amplitude scattered signals, but no isolated and repeatable echo peak corresponding to the target depth.



\## Outdoor Soil Measurements



Additional outdoor measurements were performed to check whether the negative soil result was specific to the laboratory soil sample.



Several outdoor soil conditions were tested, including dry and moist soil areas.



The measurements again showed no reproducible underground target echo.



This supported the conclusion that the problem was not only related to one soil sample, but to the general difficulty of using 40 kHz ultrasound in soil.



\## Urban Surface Measurements



Urban hard surfaces such as asphalt, paving stones, and garden wall surfaces were also tested.



These surfaces produced stronger surface-related responses than soil, but no clear deeper underground return was observed.



The asphalt-above-pipe test did not produce a clear difference from asphalt-only measurements.



\## Main Experimental Conclusion



The hardware platform works in favorable media such as water and against hard reference surfaces.



However, the same system does not produce reproducible buried-target echoes in soil at 40 kHz.



The main reason is the physical behavior of soil:



\- Strong attenuation

\- Granular scattering

\- Multi-path propagation

\- Transducer-soil impedance mismatch

\- Transmitter ringdown and blind-zone effects



The project therefore concludes that 40 kHz ultrasonic underground object detection is not feasible with this class of low-cost hardware under the tested conditions.

```



\---



\# `docs/limitations.md`



```markdown

\# Limitations



This document summarizes the main limitations of the ultrasonic underground asset search project.



The project successfully produced a working ultrasonic acquisition platform, but the original target application of underground object detection in soil was not achieved.



\## Soil Medium Limitation



The largest limitation is the soil medium itself.



Soil is a heterogeneous granular medium. Unlike water or air, it contains solid particles, pores, moisture, organic material, and irregular boundaries. These properties cause strong attenuation and scattering of ultrasonic waves.



At 40 kHz, the acoustic wavelength is comparable to many soil inhomogeneities. This makes the received signal difficult to interpret because the receiver does not observe a single clean echo. Instead, it receives a mixture of scattered and delayed energy.



\## Attenuation



The received signal in soil was much weaker than in water or hard-surface air tests.



The round-trip signal loss increases rapidly with depth. Even if the transmitter produces a high-voltage burst, much of the acoustic energy is absorbed or scattered before returning to the receiver.



This means that simply increasing receiver gain is not enough. More gain also amplifies noise, direct coupling, and soil background scatter.



\## Transducer-Soil Coupling



The selected ultrasonic transducers are suitable for air and water-like applications, but coupling their acoustic energy into soil is difficult.



There is a large acoustic impedance mismatch between the transducer face, the coupling layer, and the soil. Ultrasonic gel improves the contact condition, but it does not fully solve the coupling problem.



As a result, a significant part of the acoustic energy is reflected or lost at the interface before entering the soil.



\## Ringdown and Blind Zone



The transmitter and transducer continue to oscillate for a short time after each burst.



This ringdown dominates the early part of the received waveform and creates a blind zone. Targets with short round-trip times can be hidden inside this ringdown interval.



In the soil depth experiments, this was especially important for shallow target depths such as 5 cm and 10 cm.



\## Comparator Stage Not Populated



Sensor Card v2.1 includes an LM393 comparator and envelope detection stage, but this section was not populated during the final experiments.



The ADC waveform acquisition path was used instead because it provides the full signal for offline analysis.



The unpopulated comparator stage is a limitation of the final hardware validation, but it does not change the main conclusion. Since no clear and repeatable soil echo was present in the ADC waveform, a simple comparator threshold would not have produced reliable detection either.



\## Soil Characterization



The soil samples were not characterized with laboratory-grade geotechnical measurements.



Parameters such as moisture percentage, particle-size distribution, compaction level, density, and organic content were not measured with high precision.



This limits the ability to generalize exact numerical attenuation values from the experiments. However, the negative result was observed across multiple soil and surface conditions, which supports the broader conclusion that 40 kHz ultrasound is not suitable for this application with the tested hardware class.



\## Measurement Equipment and Validation



The project was developed as a low-cost academic prototype.



Although the system was tested with standard laboratory instruments and verified in reference media, a more advanced validation setup could include:



\- Calibrated hydrophone or ultrasonic receiver

\- Controlled soil test rig

\- Known acoustic source calibration

\- Better transducer mounting pressure control

\- More precise soil moisture and density measurement

\- Automated frame averaging and statistical signal detection



These improvements could produce more detailed data, but they would not remove the fundamental physical difficulties of 40 kHz ultrasound in soil.



\## Future Work



Future work should not simply increase the gain of the existing 40 kHz system.



More promising directions include:



\- Lower-frequency acoustic or seismic excitation

\- Larger and better-coupled transducers

\- Contact-based mechanical excitation

\- Multi-sensor receiver arrays

\- Controlled soil characterization experiments

\- Alternative methods such as electromagnetic or ground-penetrating radar approaches



The current hardware platform may still be useful for ultrasonic experiments in water, air-coupled hard-surface measurements, educational signal acquisition, and analog front-end development.

```




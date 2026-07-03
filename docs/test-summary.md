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


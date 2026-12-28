# Parts and buying guide

[Bill of materials](../hardware/BOM.csv) · [Printable footprint check](fit-check.pdf) · [Assembly guide](../hardware) · [Case files](../enclosure)

Pick the build you want before buying. The **wire version** is the least expensive route. You can substitute a right-angle SMA socket when you already have an antenna.

| Build | Gather |
|---|---|
| USB bench, as tested | XIAO RP2040, XL1278-SMT, eight short connections, 45 cm wire, USB-C data cable. Add the NSS pull-up and local bypass capacitors when wiring a new unit. |
| Wi-Fi, target under €15 | Headerless XIAO ESP32C3 with Wi-Fi antenna, XL1278-SMT, one A2 PCB, three 0805 passives, 45–46 cm wire. Reuse an existing USB-C supply and cable. |
| Cased SMA build | Same Wi-Fi board with a right-angle SMA jack in place of the wire, a separate VHF receive antenna, one base, one SMA lid and four 2.5 × 18 mm thread-forming screws for plastic. |
| Cased wire build | The wire version with one base, one wire lid and four shorter 2.5 × 12 mm screws. |

These are shopping lists for self-assembly. No preassembled receiver is offered here. The Wi-Fi build still needs a physical test.

## Price check

Example prices displayed on 28 December 2026. Single-unit prices, seller availability, VAT and regional pricing can change. Shipping, import charges, minimum order quantities, spare boards and tools can make a first order cost more.

| Part | AliExpress, Belgian storefront | European distributors |
|---|---:|---:|
| XIAO ESP32C3 | [€6.37, select **1pc**](https://nl.aliexpress.com/item/1005006979844970.html) | [€5.90, Go Tronic](https://www.gotronic.fr/art-carte-xiao-esp32c3-35643.htm) |
| XL1278-SMT, advertised for 433 MHz | [€3.99, blue PCB](https://nl.aliexpress.com/item/1005005075399016.html) | [€5.56, vipitec](https://www.vipitec.de/produkt/xl1278-smt-433-mhz-lora-transceiver-1-8-3-6-v-433-mhz-spi-sx1278_06-0004-00003) |
| **Modules subtotal** | **€10.36** | **€11.46** |
| PCB share, assumed | €1.00 | €1.00 |
| Passives and wire, assumed | €0.30 | €0.30 |
| **Estimated per unit** | **€11.66** | **€12.76** |

The last two costs are planning allowances for a shared PCB order and parts bought in quantity. Replace them with your own quote. The totals exclude USB accessories, optional SMA hardware, external VHF antenna, enclosure and fasteners. The €15 figure is a **parts target**. For a first order, divide the landed batch price by the number of boards you will actually build.

The [Seeed store](https://www.seeedstudio.com/Seeed-XIAO-ESP32C3-p-5431.html) also sells part **113991054**. On the linked AliExpress listing the cheapest default variant was **7-Pin(5pcs)**, a set of headers. Select **1pc** and check for the controller and antenna in the photos.

## What to check in the listing

- **Controller.** Standard 21 × 17.8 mm XIAO ESP32C3, USB-C, no soldered headers. The production board has two rows of seven pads. Include the small 2.4 GHz antenna. SuperMini, OLED, C6 and Plus boards have not been qualified for this design.
- **Radio.** Match the exact blue XL1278-SMT layout in the [fit sheet](fit-check.pdf). Look for twelve control contacts at 1.27 mm pitch, two antenna-side contacts and an exposed DIO2. Neither a generic SX1278 description nor a 433 MHz rating proves fit or sensitivity at 162 MHz. The bench radio came from the HALJIA listing. Other sellers' boards have not been tested. Leave the little 433 MHz spring out of this build.
- **Passives.** Buy 0805 imperial (2012 metric), 100 nF X7R, 10 µF X5R or X7R, both rated 10 V or higher, and 10 kΩ. Check that the capacitor kit includes the 10 µF value in the correct size.
- **Optional socket.** [BAT Wireless BWSMA-KWE-Z001, LCSC C496551](https://www.lcsc.com/product-detail/RF-Connectors-Coaxial-Connectors_BAT-WIRELESS-BWSMA-KWE-Z001_C496551.html) is a 50 Ω right-angle, standard-polarity SMA female through-hole jack. Match [the drawing on page 6](https://evelta.com/content/datasheets/503-BWSMA-KWE-Z001.pdf#page=6). A2 uses five 1.40 mm holes, four stakes on a 5.10 mm square, a 6.40 mm axis height and a 14.50 mm overall length. Vertical, edge-launch and RP-SMA connectors are unsuitable.
- **Case.** Use four 2.5 mm thread-forming screws for plastic. The tall SMA lid takes 18 mm screws and the wire lid takes 12 mm. Choose heads under 5.4 mm diameter. See the [printing notes](../enclosure).

## Amazon

The Belgian product pages matched the controller and radio listings. The other links use the same catalogue IDs by region. Stock, pack size and even whether the local page resolves were not verified in every market. Use the adjacent search if a listing is unavailable. Compare the photos with the template before ordering.

| Store | Controller | Radio | Optional and bulk parts |
|---|---|---|---|
| Belgium | [XIAO](https://www.amazon.com.be/dp/B0B94JZ2YF) · [search](https://www.amazon.com.be/s?k=Seeed+Studio+XIAO+ESP32C3+113991054) | [HALJIA](https://www.amazon.com.be/dp/B079DKVTBJ) · [search](https://www.amazon.com.be/s?k=HALJIA+XL1278+SMT+SX1278+433MHz) | [SMA](https://www.amazon.com.be/s?k=SMA+female+PCB+right+angle+SMA+KWE) · [0805](https://www.amazon.com.be/s?k=0805+SMD+resistor+capacitor+kit) |
| Germany | [XIAO](https://www.amazon.de/dp/B0B94JZ2YF) · [search](https://www.amazon.de/s?k=Seeed+Studio+XIAO+ESP32C3+113991054) | [HALJIA](https://www.amazon.de/dp/B079DKVTBJ) · [search](https://www.amazon.de/s?k=HALJIA+XL1278+SMT+SX1278+433MHz) | [SMA](https://www.amazon.de/s?k=SMA+female+PCB+right+angle+SMA+KWE) · [0805](https://www.amazon.de/s?k=0805+SMD+resistor+capacitor+kit) |
| France | [XIAO](https://www.amazon.fr/dp/B0B94JZ2YF) · [search](https://www.amazon.fr/s?k=Seeed+Studio+XIAO+ESP32C3+113991054) | [HALJIA](https://www.amazon.fr/dp/B079DKVTBJ) · [search](https://www.amazon.fr/s?k=HALJIA+XL1278+SMT+SX1278+433MHz) | [SMA](https://www.amazon.fr/s?k=SMA+female+PCB+right+angle+SMA+KWE) · [0805](https://www.amazon.fr/s?k=0805+SMD+resistor+capacitor+kit) |
| Spain | [XIAO](https://www.amazon.es/dp/B0B94JZ2YF) · [search](https://www.amazon.es/s?k=Seeed+Studio+XIAO+ESP32C3+113991054) | [HALJIA](https://www.amazon.es/dp/B079DKVTBJ) · [search](https://www.amazon.es/s?k=HALJIA+XL1278+SMT+SX1278+433MHz) | [SMA](https://www.amazon.es/s?k=SMA+female+PCB+right+angle+SMA+KWE) · [0805](https://www.amazon.es/s?k=0805+SMD+resistor+capacitor+kit) |
| United States | [XIAO](https://www.amazon.com/dp/B0B94JZ2YF) · [search](https://www.amazon.com/s?k=Seeed+Studio+XIAO+ESP32C3+113991054) | [HALJIA](https://www.amazon.com/dp/B079DKVTBJ) · [search](https://www.amazon.com/s?k=HALJIA+XL1278+SMT+SX1278+433MHz) | [SMA](https://www.amazon.com/s?k=SMA+female+PCB+right+angle+SMA+KWE) · [0805](https://www.amazon.com/s?k=0805+SMD+resistor+capacitor+kit) |

## AliExpress searches

[Standard XIAO ESP32C3](https://www.aliexpress.com/wholesale?SearchText=Seeed+Studio+XIAO+ESP32C3) · [XL1278-SMT](https://www.aliexpress.com/wholesale?SearchText=XL1278-SMT+SX1278) · [Right-angle SMA](https://www.aliexpress.com/wholesale?SearchText=SMA+KWE+female+PCB+right+angle+SMA+KWE) · [0805 capacitors](https://www.aliexpress.com/wholesale?SearchText=0805+10uF+10V+X5R+100nF+X7R) · [0805 resistors](https://www.aliexpress.com/wholesale?SearchText=0805+10k+resistor) · [Screws](https://www.aliexpress.com/wholesale?SearchText=2.5x18+2.5x12+self+tapping+screw+plastic)

Links are untracked examples. Check your selected variant, unit price, taxes and shipping before checkout.

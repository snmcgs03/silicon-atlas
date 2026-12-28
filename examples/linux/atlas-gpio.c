// SPDX-License-Identifier: GPL-2.0
/*
 * GPIO controller of the Silicon Atlas SoC (rtl/soc/soc_gpio.sv), compatible "atlas,gpio".
 * 32 lines; interrupts on rising input edges, through one PLIC source.
 * Registers: 0x00 IN, 0x04 OUT, 0x08 OE, 0x0C RISE_IE, 0x10 RISE_IP (write 1 to clear).
 * Silicon Atlas, Volume 31.
 */
#include <linux/bitops.h>
#include <linux/gpio/driver.h>
#include <linux/interrupt.h>
#include <linux/io.h>
#include <linux/irq.h>
#include <linux/irqchip/chained_irq.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/spinlock.h>

#define ATLAS_GPIO_IN		0x00
#define ATLAS_GPIO_OUT		0x04
#define ATLAS_GPIO_OE		0x08
#define ATLAS_GPIO_RISE_IE	0x0c
#define ATLAS_GPIO_RISE_IP	0x10
#define ATLAS_GPIO_NR		32

struct atlas_gpio {
	struct gpio_chip gc;
	void __iomem *base;
	raw_spinlock_t lock;		/* read-modify-write of OUT, OE and RISE_IE */
};

static void atlas_gpio_rmw(struct atlas_gpio *g, u32 reg, u32 mask, bool set)
{
	unsigned long flags;
	u32 v;

	raw_spin_lock_irqsave(&g->lock, flags);
	v = readl(g->base + reg);
	writel(set ? v | mask : v & ~mask, g->base + reg);
	raw_spin_unlock_irqrestore(&g->lock, flags);
}

static int atlas_gpio_get(struct gpio_chip *gc, unsigned int off)
{
	struct atlas_gpio *g = gpiochip_get_data(gc);

	return !!(readl(g->base + ATLAS_GPIO_IN) & BIT(off));
}

static void atlas_gpio_set(struct gpio_chip *gc, unsigned int off, int val)
{
	atlas_gpio_rmw(gpiochip_get_data(gc), ATLAS_GPIO_OUT, BIT(off), val);
}

static int atlas_gpio_get_direction(struct gpio_chip *gc, unsigned int off)
{
	struct atlas_gpio *g = gpiochip_get_data(gc);

	return readl(g->base + ATLAS_GPIO_OE) & BIT(off) ? GPIO_LINE_DIRECTION_OUT : GPIO_LINE_DIRECTION_IN;
}

static int atlas_gpio_direction_input(struct gpio_chip *gc, unsigned int off)
{
	atlas_gpio_rmw(gpiochip_get_data(gc), ATLAS_GPIO_OE, BIT(off), false);
	return 0;
}

static int atlas_gpio_direction_output(struct gpio_chip *gc, unsigned int off, int val)
{
	struct atlas_gpio *g = gpiochip_get_data(gc);

	atlas_gpio_rmw(g, ATLAS_GPIO_OUT, BIT(off), val);	/* value first, then drive: no glitch */
	atlas_gpio_rmw(g, ATLAS_GPIO_OE, BIT(off), true);
	return 0;
}

/* ---- interrupts: rising edges only ---- */
static void atlas_gpio_irq_ack(struct irq_data *d)
{
	struct atlas_gpio *g = gpiochip_get_data(irq_data_get_irq_chip_data(d));

	writel(BIT(irqd_to_hwirq(d)), g->base + ATLAS_GPIO_RISE_IP);
}

static void atlas_gpio_irq_mask(struct irq_data *d)
{
	struct gpio_chip *gc = irq_data_get_irq_chip_data(d);

	atlas_gpio_rmw(gpiochip_get_data(gc), ATLAS_GPIO_RISE_IE, BIT(irqd_to_hwirq(d)), false);
	gpiochip_disable_irq(gc, irqd_to_hwirq(d));
}

static void atlas_gpio_irq_unmask(struct irq_data *d)
{
	struct gpio_chip *gc = irq_data_get_irq_chip_data(d);

	gpiochip_enable_irq(gc, irqd_to_hwirq(d));
	atlas_gpio_rmw(gpiochip_get_data(gc), ATLAS_GPIO_RISE_IE, BIT(irqd_to_hwirq(d)), true);
}

static int atlas_gpio_irq_set_type(struct irq_data *d, unsigned int type)
{
	if (type != IRQ_TYPE_EDGE_RISING)
		return -EINVAL;		/* the hardware detects rising edges only */
	irq_set_handler_locked(d, handle_edge_irq);
	return 0;
}

static const struct irq_chip atlas_gpio_irq_chip = {
	.name		= "atlas-gpio",
	.irq_ack	= atlas_gpio_irq_ack,
	.irq_mask	= atlas_gpio_irq_mask,
	.irq_unmask	= atlas_gpio_irq_unmask,
	.irq_set_type	= atlas_gpio_irq_set_type,
	.flags		= IRQCHIP_IMMUTABLE,
	GPIOCHIP_IRQ_RESOURCE_HELPERS,
};

static void atlas_gpio_irq_handler(struct irq_desc *desc)
{
	struct gpio_chip *gc = irq_desc_get_handler_data(desc);
	struct irq_chip *chip = irq_desc_get_chip(desc);
	struct atlas_gpio *g = gpiochip_get_data(gc);
	unsigned long pending;
	unsigned int bit;

	chained_irq_enter(chip, desc);
	pending = readl(g->base + ATLAS_GPIO_RISE_IP) & readl(g->base + ATLAS_GPIO_RISE_IE);
	for_each_set_bit(bit, &pending, ATLAS_GPIO_NR)
		generic_handle_domain_irq(gc->irq.domain, bit);
	chained_irq_exit(chip, desc);
}

static int atlas_gpio_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct gpio_irq_chip *girq;
	struct atlas_gpio *g;
	int irq;

	g = devm_kzalloc(dev, sizeof(*g), GFP_KERNEL);
	if (!g)
		return -ENOMEM;
	g->base = devm_platform_ioremap_resource(pdev, 0);
	if (IS_ERR(g->base))
		return PTR_ERR(g->base);
	raw_spin_lock_init(&g->lock);
	writel(0, g->base + ATLAS_GPIO_RISE_IE);		/* start with interrupts off and nothing pending */
	writel(~0u, g->base + ATLAS_GPIO_RISE_IP);

	g->gc.label = dev_name(dev);
	g->gc.parent = dev;
	g->gc.owner = THIS_MODULE;
	g->gc.base = -1;
	g->gc.ngpio = ATLAS_GPIO_NR;
	g->gc.get = atlas_gpio_get;
	g->gc.set = atlas_gpio_set;
	g->gc.get_direction = atlas_gpio_get_direction;
	g->gc.direction_input = atlas_gpio_direction_input;
	g->gc.direction_output = atlas_gpio_direction_output;

	irq = platform_get_irq_optional(pdev, 0);
	if (irq > 0) {
		girq = &g->gc.irq;
		gpio_irq_chip_set_chip(girq, &atlas_gpio_irq_chip);
		girq->parent_handler = atlas_gpio_irq_handler;
		girq->num_parents = 1;
		girq->parents = devm_kcalloc(dev, 1, sizeof(*girq->parents), GFP_KERNEL);
		if (!girq->parents)
			return -ENOMEM;
		girq->parents[0] = irq;
		girq->default_type = IRQ_TYPE_NONE;
		girq->handler = handle_bad_irq;
	}
	return devm_gpiochip_add_data(dev, &g->gc, g);
}

static const struct of_device_id atlas_gpio_of_match[] = {
	{ .compatible = "atlas,gpio" },
	{ }
};
MODULE_DEVICE_TABLE(of, atlas_gpio_of_match);

static struct platform_driver atlas_gpio_driver = {
	.probe = atlas_gpio_probe,
	.driver = { .name = "atlas-gpio", .of_match_table = atlas_gpio_of_match },
};
module_platform_driver(atlas_gpio_driver);

MODULE_DESCRIPTION("Silicon Atlas SoC GPIO controller");
MODULE_AUTHOR("Shashank Nadig M");
MODULE_LICENSE("GPL");

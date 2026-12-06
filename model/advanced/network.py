"""A multispectral U-Net with a transferred SSL4EO-S12 ResNet-18 stem."""
import torch
from torch import nn
from torch.nn import functional as F

from model.advanced.imagery import BANDS

CLASSES = ('building', 'populated_built_area', 'vegetated_land', 'water', 'bare_ground')


def block(cin, cout, stride=1):
    return nn.Sequential(nn.Conv2d(cin, cout, 3, stride=stride, padding=1, bias=False),
                         nn.BatchNorm2d(cout), nn.SiLU(),
                         nn.Conv2d(cout, cout, 3, padding=1, bias=False),
                         nn.BatchNorm2d(cout), nn.SiLU())


class SentinelUNet(nn.Module):
    def __init__(self):
        super().__init__()
        n = len(BANDS)
        self.stem = nn.Conv2d(n, 64, 7, stride=2, padding=3, bias=False)
        self.stem_norm = nn.BatchNorm2d(64)
        self.detail = block(n + 2, 16)
        self.down1 = block(64, 24)
        self.down2 = block(24, 32, stride=2)
        self.down3 = block(32, 48, stride=2)
        self.dropout = nn.Dropout2d(.15)
        self.up2 = block(48 + 32, 32)
        self.up1 = block(32 + 24, 24)
        self.up0 = block(24 + 16, 16)
        self.logits = nn.Conv2d(16, len(CLASSES), 1)

    def initialize_stem(self, path):
        state = torch.load(path, weights_only=True, map_location='cpu')
        weights = state['conv1.weight'][:, list(BANDS.values())]
        with torch.no_grad():
            self.stem.weight.copy_(weights)
        self.stem_norm.load_state_dict({k[4:]: v for k, v in state.items() if k.startswith('bn1.')})

    @staticmethod
    def join(x, skip):
        up = F.interpolate(x, size=skip.shape[-2:], mode='bilinear', align_corners=False)
        return torch.cat((up, skip), dim=1)

    def forward(self, x):
        red, nir, swir = (x[:, i:i + 1] for i in (2, 6, 8))
        ndvi = (nir - red) / (nir + red + .02)
        ndbi = (swir - nir) / (swir + nir + .02)
        x0 = self.detail(torch.cat((x, ndvi, ndbi), dim=1))
        x1 = self.down1(F.relu(self.stem_norm(self.stem(x))))
        x2 = self.down2(x1)
        x3 = self.dropout(self.down3(x2))
        y2 = self.up2(self.join(x3, x2))
        y1 = self.up1(self.join(y2, x1))
        return self.logits(self.up0(self.join(y1, x0)))

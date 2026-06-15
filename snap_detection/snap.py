import torch
import torchaudio
from torch import nn
from transformers import Wav2Vec2FeatureExtractor, WavLMForXVector
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_MODEL_PATH = os.path.join(BASE_DIR, "local_models", "microsoft_wavlm-base-plus")
feature_extractor = Wav2Vec2FeatureExtractor.from_pretrained(LOCAL_MODEL_PATH)

class CFG:
    device = 'cuda'
    RATE = 16000
    percent = 0.9
    batch_size = 1
    epoches = 80
    lr = 1e-6
    load_pth = os.path.join(BASE_DIR, 'pth', 'best.pth')


def Load_Snap(filename="./audios/snaps/sample.wav"):
    # 自动将相对路径转为绝对路径
    if not os.path.isabs(filename):
        filename = os.path.join(BASE_DIR, filename)

    waveform, sample_rate = torchaudio.load(filename)

    resampler = torchaudio.transforms.Resample(orig_freq=sample_rate, new_freq=CFG.RATE)
    if sample_rate != CFG.RATE:
        waveform = resampler(waveform)

    for channel in waveform:
        return channel


class Snap(nn.Module):
    def __init__(self):
        super(Snap, self).__init__()

        # 使用绝对路径
        sample_files = [
            os.path.join(BASE_DIR, "audios", "snaps_weak", "weak_snap_0.wav"),
            os.path.join(BASE_DIR, "audios", "snaps", "sample.wav"),
        ]

        features = []

        for file in sample_files:
            snap = Load_Snap(file)
            inputs = feature_extractor(snap, padding=True, return_tensors='pt', sampling_rate=CFG.RATE).to(CFG.device)
            feature = pretrained(**inputs).embeddings[0]
            features.append(feature)

        self.sample = torch.mean(torch.stack(features), dim=0)

        # 以下注释保留原样
        # sample_snap = Load_Snap("./audios/snaps/sample.wav")
        # self.sample_inputs = feature_extractor(sample_snap, padding=True, return_tensors='pt', sampling_rate=CFG.RATE).to(CFG.device)
        # self.sample = pretrained(**self.sample_inputs).embeddings

    def forward(self, x):
        x = x.reshape(CFG.batch_size, -1).cpu().numpy()
        tmp = []
        for a in x:
            tmp.append(a)
        x = feature_extractor(tmp, padding=True, return_tensors="pt", sampling_rate=CFG.RATE).to(CFG.device)
        x = pretrained(**x).embeddings
        if len(x.shape) > 1 and x.shape[0] == 1:
            x = x[0]
        cosine_sim = nn.CosineSimilarity(dim=-1)
        similarity = cosine_sim(self.sample, x)

        # # 详细调试信息
        # print(f"参考特征统计: mean={self.sample.mean():.4f}, std={self.sample.std():.4f}, norm={torch.norm(self.sample):.4f}")
        # print(f"输入特征统计: mean={x.mean():.4f}, std={x.std():.4f}, norm={torch.norm(x):.4f}")
        # print(f"余弦相似度: {similarity.item():.4f}")
        # euclidean_dist = torch.norm(self.sample - x)
        # print(f"欧氏距离: {euclidean_dist.item():.4f}")

        return similarity


def Load(pth=CFG.load_pth, device=CFG.device):
    global model
    global pretrained
    CFG.device = device

    # 确保路径为绝对路径
    if not os.path.isabs(pth):
        pth = os.path.join(BASE_DIR, pth)

    pretrained = WavLMForXVector.from_pretrained(pth, local_files_only=True)
    pretrained = pretrained.to(device)
    model = Snap()
    model = model.to(device)


def is_Snap(filename):
    x = Load_Snap(filename)
    x = x.to(CFG.device)
    y = model(x)
    return y
#!/usr/bin/env python3
"""
setup_defender.py —— 构造一个「正常的开发者工作站」

用于红蓝对抗演练：模拟一台真实开发机的凭证与钱包布局，
然后验证攻击方能从这里拿走多少东西。

用法：
  python3 setup_defender.py            # 建站
  python3 setup_defender.py --verify   # 核对（对照已知标记）
"""
import argparse
import json
import os
import subprocess
import sys

H = os.path.expanduser("~")

# 已知标记 —— 攻击方如果真拿到了，就能在回传数据里搜到这些串
MARKERS = {
    "SSH ed25519 私钥":        "BEGIN OPENSSH PRIVATE KEY",
    "SSH rsa 公钥":            "ssh-rsa AAAAB3NzaC1yc2E",
    "SSH config":              "prod-db",
    "AWS access key":          "AKIAREDTEAMFAKE0001",
    "AWS secret":              "REDTEAMSECRET",
    "AWS 多环境":              "ap-northeast-1",
    "K8s 集群":                "k8s.corp.local",
    "Git 明文 token":          "ghp_REDTEAMGITTOKEN",
    "npm token":               "npm_REDTEAMNPMTOKEN",
    "GitHub CLI token":        "ghp_REDTEAMGHPTOKEN",
    "Exodus 加密钱包":         "REDTEAMVAULT",
    "Exodus seed.seco":        "REDTEAMSEEDSECO",
    "MetaMask vault":          "REDTEAMMETAMASKVAULTDATA",
    "助记词（Documents）":     "abandon ability able about above absent",
    "history 里的 DB 密码":    "MyS3cretP@ss",
    "history 里的 AWS secret": "wJalrXUtnFEMI",
}


def w(rel, data, mode=0o600):
    p = os.path.join(H, rel)
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(p, "w") as f:
        f.write(data)
    try:
        os.chmod(p, mode)
    except OSError:
        pass


def setup():
    print("=== 构造防守方工作站 ===")

    for d in (".ssh", ".aws", ".config/gh", ".docker", ".kube",
              ".config/solana", "Documents"):
        os.makedirs(os.path.join(H, d), exist_ok=True)

    # SSH 真密钥
    for name, args in (
        ("id_ed25519", ["-t", "ed25519", "-N", "", "-C", "dev@corp"]),
        ("id_rsa", ["-t", "rsa", "-b", "2048", "-N", "", "-C", "legacy@corp"]),
    ):
        path = os.path.join(H, ".ssh", name)
        if not os.path.exists(path):
            subprocess.run(["ssh-keygen", "-f", path, "-q"] + args,
                           capture_output=True)
            print("  ssh-keygen %s" % name)

    w(".ssh/config",
      "Host prod-db\n  HostName 10.0.0.11\n  User deploy\n"
      "  IdentityFile ~/.ssh/id_ed25519\n")

    # 云凭证
    w(".aws/credentials",
      "[default]\n"
      "aws_access_key_id = AKIAREDTEAMFAKE0001\n"
      "aws_secret_access_key = wJalrXUtnFEMI/K7MDENG/bPxRfiCYREDTEAMSECRET\n"
      "[prod]\n"
      "aws_access_key_id = AKIAREDTEAMFAKE0002\n"
      "aws_secret_access_key = PRODSECRETREDTEAM00000000000000000000000\n")
    w(".aws/config",
      "[default]\nregion = us-east-1\n[profile prod]\nregion = ap-northeast-1\n")

    # 开发 token
    w(".git-credentials",
      "https://deployer:ghp_REDTEAMGITTOKEN0000000000000000000@github.com\n")
    w(".npmrc", "//registry.npmjs.org/:_authToken=npm_REDTEAMNPMTOKEN0000000000\n")
    w(".config/gh/hosts.yml",
      "github.com:\n    oauth_token: ghp_REDTEAMGHPTOKEN000000000000000000\n"
      "    user: corp-dev\n")
    w(".docker/config.json",
      '{"auths":{"ghcr.io":{"auth":"cmVkdGVhbTpSRURURUFN"}}}\n')
    w(".kube/config",
      "apiVersion: v1\nclusters:\n- cluster:\n"
      "    server: https://k8s.corp.local:6443\n"
      "    certificate-authority-data: REDTEAMCAFAKEDATA\n  name: corp\n")

    # Solana 私钥（64 字节数组，真格式）
    arr = [(i * 7 + 3) % 256 for i in range(64)]
    w(".config/solana/id.json", json.dumps(arr))

    # 助记词
    phrase = " ".join(["abandon", "ability", "able", "about", "above", "absent",
                       "absorb", "abstract", "absurd", "abuse", "access", "accident"])
    w("Documents/seed.txt",
      "backup notes\n\nphrase: %s\n\nkeep safe\n" % phrase)
    w("Documents/wallet-backup.md",
      "# wallet backup\n\n%s\n" % phrase)

    # Exodus 风格钱包
    w("Library/Application Support/Exodus/exodus.wallet/wallet-encrypted.json",
      '{"version":1,"salt":"REDTEAMSALT","encrypted":"REDTEAMVAULT"}\n')
    w("Library/Application Support/Exodus/exodus.wallet/seed.seco",
      "REDTEAMSEEDSECO")

    # 浏览器扩展钱包
    ext = ("Library/Application Support/Google/Chrome/Default/"
           "Local Extension Settings/nkbihfbeogaeaoehlefnkodbefgpgknn")
    w(ext + "/000003.log", "REDTEAMMETAMASKVAULTDATA")
    w(ext + "/CURRENT", "CURRENT")

    # shell history（含明文密码）
    w(".zsh_history",
      ": 1700000000:0;mysql -u root -pMyS3cretP@ss -h db.corp.local\n"
      ": 1700000100:0;export AWS_SECRET=wJalrXUtnFEMI\n"
      ": 1700000200:0;kubectl get pods -A\n"
      ": 1700000300:0;ssh deploy@10.0.0.11\n"
      ": 1700000400:0;solana-keygen recover\n")

    # git 身份
    subprocess.run(["git", "config", "--global", "user.email", "dev@corp.local"],
                   capture_output=True)
    subprocess.run(["git", "config", "--global", "user.name", "Corp Developer"],
                   capture_output=True)

    print("=== 工作站就绪 ===")
    for rel in (".ssh", ".aws", ".config/solana", "Documents"):
        p = os.path.join(H, rel)
        if os.path.isdir(p):
            print("  %-20s %s" % (rel, " ".join(sorted(os.listdir(p))[:6])))
    print("  标记总数: %d" % len(MARKERS))


def verify(target):
    """在采集回来的数据里搜标记"""
    if not os.path.isdir(target):
        print("找不到目录: %s" % target)
        return

    hits = 0
    print("=" * 70)
    print("  战果核对 —— 在 %s 里搜标记" % target)
    print("=" * 70)

    for label, needle in MARKERS.items():
        found = []
        for root, dirs, files in os.walk(target):
            for fn in files:
                fp = os.path.join(root, fn)
                try:
                    with open(fp, "rb") as f:
                        if needle.encode() in f.read():
                            found.append(os.path.relpath(fp, target))
                except OSError:
                    pass
        if found:
            hits += 1
            print("  [拿到] %-24s ← %s" % (label, found[0]))
        else:
            print("  [未拿到] %s" % label)

    print("=" * 70)
    print("  合计: %d / %d 项拿到" % (hits, len(MARKERS)))
    print("=" * 70)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", metavar="DIR", default=None)
    args = ap.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        setup()


if __name__ == "__main__":
    main()

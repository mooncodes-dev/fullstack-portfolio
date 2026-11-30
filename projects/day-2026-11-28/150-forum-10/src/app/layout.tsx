import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "자취 생활 포럼",
  description: "자취 생활의 노하우와 소품을 공유하고, 사진을 파일로 업로드할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

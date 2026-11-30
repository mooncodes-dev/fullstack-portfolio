import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "장마철 강수량 기록 페이지",
  description: "장마철 강수량과 침수 대비를 기록하고, 사진을 파일로 업로드할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

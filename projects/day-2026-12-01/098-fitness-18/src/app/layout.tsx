import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "테니스 연습 기록 사이트",
  description: "테니스 연습과 경기 기록을 공유하고, 경기 사진을 파일로 업로드할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

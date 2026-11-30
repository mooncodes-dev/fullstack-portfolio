import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "바이올린 연주곡 감상 페이지",
  description: "좋아하는 바이올린 연주곡과 협주를 기록하고, 연주 사진을 파일로 업로드할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

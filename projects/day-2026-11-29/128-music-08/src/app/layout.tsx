import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "칼림바 연주 기록 페이지",
  description: "연습한 칼림바 곡과 악보를 기록하고, 악보 사진을 파일로 업로드할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "운동 플레이리스트 사이트",
  description: "운동할 때 듣는 신나는 플레이리스트를 공유하고, 플레이리스트 사진을 파일로 업로드할 수 있다. 방문자가 플레이리스트에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

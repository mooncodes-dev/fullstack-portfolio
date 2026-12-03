import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "천문 관측 날씨 정보",
  description: "천문 관측지별 날씨와 관측 조건을 제공하고, 관측지 사진을 파일로 업로드할 수 있다. 방문자가 날씨 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

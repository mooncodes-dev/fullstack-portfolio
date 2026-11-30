import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캠핑장 우천 날씨 사이트",
  description: "캠핑장 우천 시 날씨와 대피 정보를 제공하고, 캠핑장 사진을 파일로 업로드할 수 있다. 방문자가 날씨 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

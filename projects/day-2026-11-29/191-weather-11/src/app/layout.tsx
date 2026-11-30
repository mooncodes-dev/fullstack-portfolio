import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "야외 공연 날씨 기록 페이지",
  description: "야외 공연일의 날씨와 우천 대비를 기록하고, 공연 사진을 파일로 업로드할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}

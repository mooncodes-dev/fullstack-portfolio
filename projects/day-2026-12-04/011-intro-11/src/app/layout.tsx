import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "자전거 여행자의 자기소개 페이지",
  description: "자전거로 국토를 누빈 여행자의 라이딩 기록과 코스를 소개하고, 코스 사진을 파일로 업로드할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
